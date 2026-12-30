from django.contrib import messages
from django.db.models import Case, Value, When
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required, school_admin_only, superadmin_only
from accounts.once import first_time
from library.views_files import stream

from .forms import PaymentForm, PaymentInfoForm, PlanForm
from .models import Payment, PaymentInfo, Plan
from .services import access_state, approve_payment, reject_payment


@school_admin_only
def school_billing(request):
    school = request.user.school
    initial = {"plan": None if school.plan.monthly_price == 0 and not school.plan.is_custom else school.plan}
    form = PaymentForm(request.POST or None, request.FILES or None, instance=Payment(school=school), initial=initial)
    if request.method == "POST" and form.is_valid():
        if not first_time(request):
            messages.info(request, "This receipt was already sent. You do not need to send it again.")
            return redirect("school_billing")
        form.save()
        messages.success(request, "Receipt sent. We will check it and update your plan.")
        return redirect("school_billing")
    return render(request, "school/billing.html", {
        "title": "Billing", "school": school, "form": form, "info": PaymentInfo.current().text,
        "state": access_state(school), "payments": school.payments.select_related("plan"),
    })


@superadmin_only
def payments(request):
    qs = Payment.objects.select_related("school", "plan", "reviewed_by")
    first = Case(When(status="pending", then=Value(0)), default=Value(1))
    return render(request, "superadmin/payments.html", {"title": "Payments", "payments": qs.order_by(first, "-created_at")[:200]})


@superadmin_only
@require_POST
def payment(request, pk):
    payment, action = get_object_or_404(Payment, pk=pk), request.POST.get("action")
    if action == "approve":
        approve_payment(payment, request.user)
    elif action == "reject":
        reason = request.POST.get("reason", "").strip()[:200]
        if not reason:
            messages.error(request, "Write a short reason so the school knows what to fix.")
            return redirect("manage_payments")
        reject_payment(payment, request.user, reason)
    else:
        return HttpResponseBadRequest("Unknown action")
    payment.refresh_from_db()
    payment.school.refresh_from_db()
    if payment.status == "approved":
        messages.success(request, f"Approved. {payment.school} is paid until {payment.school.paid_until:%d %b %Y}.")
    else:
        messages.success(request, f"The receipt from {payment.school} was not accepted.")
    return redirect("manage_payments")


@role_required("superadmin", "school_admin")
def receipt(request, pk):
    qs = Payment.objects.all() if request.user.role == "superadmin" else Payment.objects.filter(school=request.user.school)
    return stream(get_object_or_404(qs, pk=pk).receipt)


@superadmin_only
def plans(request):
    form = PaymentInfoForm(request.POST or None, instance=PaymentInfo.current())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Payment details saved. Schools see them on their billing page.")
        return redirect("manage_plans")
    return render(request, "superadmin/plans.html", {"title": "Plans", "plans": Plan.objects.all(), "form": form})


@superadmin_only
def plan(request, pk=None):
    form = PlanForm(request.POST or None, instance=get_object_or_404(Plan, pk=pk) if pk else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Plan saved.")
        return redirect("manage_plans")
    return render(request, "superadmin/form.html", {"title": "Edit plan" if pk else "Add a plan", "form": form, "back": "/manage/plans/"})
