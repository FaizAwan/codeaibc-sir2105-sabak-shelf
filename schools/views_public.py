from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from accounts.auth import home_url
from accounts.decorators import role_required, superadmin_only
from accounts.numbers import is_id
from billing.models import Plan
from library.models import Book
from library.views_files import stream

from .forms import DemoRequestForm, NewSchoolForm
from .models import DemoRequest, School
from .services import create_school


def _public_shelf():
    """{class: {subject: number of chapters}} for shared books only."""
    shelf = {}
    books = Book.objects.filter(archived_at=None, owner_school=None).select_related("class_level", "subject")
    for b in books.annotate(n=Count("lessons", filter=Q(lessons__archived_at=None))):
        subjects = shelf.setdefault(b.class_level, {})
        subjects[b.subject] = max(subjects.get(b.subject, 0), b.n)
    return [(cls, list(subjects.items())) for cls, subjects in shelf.items()]


def landing(request):
    form, sent = DemoRequestForm(), request.GET.get("sent", "")[:150]
    if request.method == "POST":
        form = DemoRequestForm(request.POST)
        if request.POST.get("website"):  # hidden from people, so only bots fill it
            return redirect("/")
        if form.is_valid():
            d = form.cleaned_data
            if not DemoRequest.objects.filter(whatsapp=d["whatsapp"], status="new").update(**d):
                form.save()
            request.session["demo_school"] = d["school_name"]
            return redirect("/?sent=1#demo")
    return render(request, "public/landing.html", {
        "form": form, "shelf": _public_shelf(), "plans": Plan.objects.all(),
        "sent": request.session.get("demo_school") if sent else None,
        "home": home_url(request.user) if request.user.is_authenticated else None,
    })


@superadmin_only
def demo_requests(request):
    if request.method == "POST":
        if not is_id(request.POST.get("id", "")):
            return HttpResponseBadRequest("Bad id")
        DemoRequest.objects.filter(pk=request.POST["id"], status="new").update(status="closed")
        messages.success(request, "Request closed.")
        return redirect("manage_demo_requests")
    return render(request, "superadmin/demo_requests.html", {"title": "Demo requests", "requests": DemoRequest.objects.select_related("school")})


@superadmin_only
@transaction.atomic
def demo_approve(request, pk):
    demo = get_object_or_404(DemoRequest.objects.select_for_update(of=("self",)), pk=pk)
    if demo.status != DemoRequest.Status.NEW:
        messages.error(request, "This request is already done.")
        return redirect("manage_demo_requests")
    initial = {"name": demo.school_name, "whatsapp": demo.whatsapp, "plan": Plan.objects.filter(name="Pilot").first()}
    form = NewSchoolForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        demo.school = create_school(data, data.pop("admin_username"), data.pop("admin_password"))
        demo.status = DemoRequest.Status.APPROVED
        demo.save()
        messages.success(request, "School added. Now tick the books it uses.")
        return redirect("manage_school", demo.school.pk)
    return render(request, "superadmin/form.html", {"title": f"New school: {demo.school_name}", "form": form, "back": "/manage/demo-requests/"})


@role_required()
def logo(request, pk):
    schools = School.objects.exclude(logo="")
    if request.user.role != "superadmin":
        schools = schools.filter(pk=request.user.school_id)
    return stream(get_object_or_404(schools, pk=pk).logo)
