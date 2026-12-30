import datetime

from django.contrib import messages
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.auth import clear_failures
from accounts.decorators import superadmin_only
from accounts.numbers import is_id
from accounts.models import User
from billing.models import Payment
from billing.services import PlanLimitError, assign_books
from library.models import Book

from .forms import NewSchoolForm, SchoolEditForm
from .models import DemoRequest, School
from .services import create_school


@superadmin_only
def dashboard(request):
    active = School.objects.filter(archived_at=None)
    soon = timezone.localdate() + datetime.timedelta(days=7)
    return render(request, "superadmin/dashboard.html", {
        "title": "Dashboard", "n_schools": active.count(),
        "n_students": User.objects.filter(role="student", is_active=True, school__archived_at=None).count(),
        "n_payments": Payment.objects.filter(status="pending").count(),
        "n_requests": DemoRequest.objects.filter(status="new").count(),
        "ending": active.exclude(status="suspended").filter(paid_until__lte=soon).select_related("plan").order_by("paid_until"),
    })


@superadmin_only
def schools(request):
    archived, q = request.GET.get("archived") == "1", request.GET.get("q", "").strip()
    qs = School.objects.filter(archived_at__isnull=not archived).select_related("plan").annotate(
        n_students=Count("users", filter=Q(users__role="student", users__is_active=True), distinct=True),
        n_books=Count("books", distinct=True),
    )
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(city__icontains=q))
    return render(request, "superadmin/schools.html", {"title": "Schools", "schools": qs, "archived": archived, "q": q})


@superadmin_only
def school_new(request):
    form = NewSchoolForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        school = create_school(data, data.pop("admin_username"), data.pop("admin_password"))
        messages.success(request, "School added on a 30-day start. Now tick the books it uses.")
        return redirect("manage_school", school.pk)
    return render(request, "superadmin/form.html", {"title": "Add a school", "form": form, "back": "/manage/schools/"})


@superadmin_only
def school_edit(request, pk):
    school = get_object_or_404(School, pk=pk)
    form = SchoolEditForm(request.POST or None, request.FILES or None, instance=school)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "School saved.")
        return redirect("manage_school", pk)
    return render(request, "superadmin/form.html", {"title": "Edit school", "form": form, "back": f"/manage/schools/{pk}/"})


@superadmin_only
def school(request, pk):
    school = get_object_or_404(School.objects.select_related("plan"), pk=pk)
    available = Book.objects.filter(archived_at=None).filter(Q(owner_school=None) | Q(owner_school=school)).select_related("class_level", "subject")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "books":
            ids = [i for i in request.POST.getlist("books") if is_id(i)]
            # Archived books are not on the form, so keep their assignment.
            keep = school.books.exclude(archived_at=None)
            try:
                assign_books(school, [*available.filter(pk__in=ids), *keep])
                messages.success(request, "Books saved.")
            except PlanLimitError as exc:
                messages.error(request, f"Not saved. {exc}")
        elif action == "admin_password":
            if not is_id(request.POST.get("id", "")):
                raise Http404
            admin = get_object_or_404(User, pk=request.POST["id"], school=school, role="school_admin")
            try:
                validate_password(request.POST.get("password", ""), admin)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                admin.set_password(request.POST["password"])
                admin.must_change_password = True
                admin.save()
                clear_failures(admin)
                messages.success(request, f"New password set for {admin.username}.")
        elif action in ("suspend", "resume"):
            school.status = School.Status.SUSPENDED if action == "suspend" else School.Status.ACTIVE
            school.save(update_fields=["status"])
            messages.success(request, "School suspended. Nobody there can log in." if action == "suspend" else "School is active again.")
        elif action in ("archive", "restore"):
            school.archived_at = timezone.now() if action == "archive" else None
            school.save(update_fields=["archived_at"])
            messages.success(request, "School archived." if action == "archive" else "School restored.")
        else:
            return HttpResponseBadRequest("Unknown action")
        return redirect("manage_school", pk)
    assigned, groups = set(school.books.values_list("pk", flat=True)), {}
    for b in available:
        groups.setdefault(b.class_level, []).append((b, b.pk in assigned))
    return render(request, "superadmin/school.html", {
        "title": school.name, "school": school, "groups": groups.items(), "admins": school.users.filter(role="school_admin"),
        "n_students": school.users.filter(role="student", is_active=True).count(), "n_teachers": school.users.filter(role="teacher", is_active=True).count(),
    })
