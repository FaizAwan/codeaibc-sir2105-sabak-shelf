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


# --- Public shelf: school first, then class, then subject -----------------
# The landing page must not render any school's books before a school is
# chosen, so the old shared-books shelf is replaced with an empty one and
# the picker below is fed step by step by shelf_data().  Every step is
# filtered on the server by the selected school: a book only appears for a
# school when it is assigned to that school (SchoolBook) and is either a
# shared catalogue book or owned by that same school.  A book owned by a
# different school can therefore never appear, even if an assignment row
# existed by mistake.  Only book and chapter titles are exposed, never
# PDF/video files or lesson content.
from django.http import JsonResponse

from .models import ClassLevel, Subject, TeachingAssignment


def _public_shelf():
    return []


def _school_books(school):
    return (
        Book.objects.filter(archived_at=None, school_books__school=school)
        .filter(Q(owner_school=None) | Q(owner_school=school))
        .select_related("class_level", "subject")
        .distinct()
    )


def shelf_data(request):
    school_id = request.GET.get("school", "")
    if not is_id(school_id):
        schools = (
            School.objects.filter(archived_at=None)
            .exclude(status=School.Status.SUSPENDED)
            .order_by("name")
        )
        return JsonResponse(
            {"schools": [{"id": s.pk, "name": s.name, "city": s.city} for s in schools]}
        )
    school = School.objects.filter(
        pk=school_id, archived_at=None
    ).exclude(status=School.Status.SUSPENDED).first()
    if school is None:
        return JsonResponse({"schools": [], "message": "That school is not available."})
    books = _school_books(school)
    class_id = request.GET.get("class", "")
    if not is_id(class_id):
        class_ids = set(books.values_list("class_level_id", flat=True))
        class_ids.update(
            TeachingAssignment.objects.filter(school=school).values_list(
                "class_level_id", flat=True
            )
        )
        classes = ClassLevel.objects.filter(pk__in=class_ids).order_by("number")
        return JsonResponse(
            {
                "school": {"id": school.pk, "name": school.name},
                "classes": [
                    {"id": c.pk, "label": f"Class {c.number}", "number": c.number}
                    for c in classes
                ],
            }
        )
    class_level = ClassLevel.objects.filter(pk=class_id).first()
    school_class_ids = set(books.values_list("class_level_id", flat=True)) | set(
        TeachingAssignment.objects.filter(school=school).values_list(
            "class_level_id", flat=True
        )
    )
    if class_level is None or class_level.pk not in school_class_ids:
        return JsonResponse(
            {
                "school": {"id": school.pk, "name": school.name},
                "subjects": [],
                "message": "No book has been added yet for this school and class.",
            }
        )
    books = books.filter(class_level=class_level)
    subject_id = request.GET.get("subject", "")
    if not is_id(subject_id):
        subjects = (
            Subject.objects.filter(pk__in=books.values_list("subject_id", flat=True))
            .annotate(
                book_count=Count("books", filter=Q(books__in=books), distinct=True)
            )
            .order_by("name")
        )
        return JsonResponse(
            {
                "school": {"id": school.pk, "name": school.name},
                "class": {"id": class_level.pk, "label": f"Class {class_level.number}"},
                "subjects": [
                    {"id": s.pk, "name": s.name, "book_count": s.book_count}
                    for s in subjects
                ],
            }
        )
    subject = Subject.objects.filter(pk=subject_id).first()
    chosen = list(books.filter(subject=subject).order_by("title")) if subject else []
    if subject is None or not chosen:
        return JsonResponse(
            {
                "school": {"id": school.pk, "name": school.name},
                "class": {"id": class_level.pk, "label": f"Class {class_level.number}"},
                "books": [],
                "message": "No book has been added yet for this school, class and subject.",
            }
        )
    return JsonResponse(
        {
            "school": {"id": school.pk, "name": school.name},
            "class": {"id": class_level.pk, "label": f"Class {class_level.number}"},
            "subject": {"id": subject.pk, "name": subject.name},
            "books": [
                {
                    "id": b.pk,
                    "title": b.title,
                    "series": b.series,
                    "edition": b.edition,
                    "author": b.author,
                    "chapters": list(
                        b.lessons.filter(archived_at=None)
                        .order_by("number", "title")
                        .values_list("title", flat=True)
                    ),
                }
                for b in chosen
            ],
        }
    )


# Corrected shelf_data: field and relation names verified against
# library/models.py, schools/models.py and library/access.py.  This final
# definition is the one schools/urls.py resolves.
from django.db.models import Exists, OuterRef

from library.models import SchoolBook


def _school_books(school):
    assigned = SchoolBook.objects.filter(book=OuterRef("pk"), school=school)
    return (
        Book.objects.filter(archived_at=None)
        .filter(Q(owner_school=None) | Q(owner_school=school))
        .annotate(_assigned=Exists(assigned))
        .filter(_assigned=True)
        .select_related("class_level", "subject")
    )


def _school_class_ids(school, books):
    ids = set(books.values_list("class_level_id", flat=True))
    ids.update(
        TeachingAssignment.objects.filter(teacher__school=school).values_list(
            "class_level_id", flat=True
        )
    )
    return ids


def shelf_data(request):
    school_id = request.GET.get("school", "")
    if not is_id(school_id):
        schools = (
            School.objects.filter(archived_at=None)
            .exclude(status=School.Status.SUSPENDED)
            .order_by("name")
        )
        return JsonResponse(
            {"schools": [{"id": s.pk, "name": s.name, "city": s.city} for s in schools]}
        )
    school = (
        School.objects.filter(pk=school_id, archived_at=None)
        .exclude(status=School.Status.SUSPENDED)
        .first()
    )
    if school is None:
        return JsonResponse({"schools": [], "message": "That school is not available."})
    school_json = {"id": school.pk, "name": school.name}
    books = _school_books(school)
    class_ids = _school_class_ids(school, books)
    class_id = request.GET.get("class", "")
    if not is_id(class_id):
        classes = ClassLevel.objects.filter(pk__in=class_ids).order_by("number")
        return JsonResponse(
            {
                "school": school_json,
                "classes": [
                    {"id": c.pk, "label": f"Class {c.number}", "number": c.number}
                    for c in classes
                ],
            }
        )
    class_level = ClassLevel.objects.filter(pk=class_id).first()
    if class_level is None or class_level.pk not in class_ids:
        return JsonResponse(
            {
                "school": school_json,
                "subjects": [],
                "message": "No book has been added yet for this school and class.",
            }
        )
    class_json = {"id": class_level.pk, "label": f"Class {class_level.number}"}
    books = books.filter(class_level=class_level)
    subject_id = request.GET.get("subject", "")
    if not is_id(subject_id):
        counts = {}
        for subject_pk in books.values_list("subject_id", flat=True):
            counts[subject_pk] = counts.get(subject_pk, 0) + 1
        subjects = Subject.objects.filter(pk__in=counts).order_by("name")
        return JsonResponse(
            {
                "school": school_json,
                "class": class_json,
                "subjects": [
                    {"id": s.pk, "name": s.name, "book_count": counts[s.pk]}
                    for s in subjects
                ],
            }
        )
    subject = Subject.objects.filter(pk=subject_id).first()
    chosen = list(books.filter(subject=subject).order_by("title")) if subject else []
    if subject is None or not chosen:
        return JsonResponse(
            {
                "school": school_json,
                "class": class_json,
                "books": [],
                "message": "No book has been added yet for this school, class and subject.",
            }
        )
    return JsonResponse(
        {
            "school": school_json,
            "class": class_json,
            "subject": {"id": subject.pk, "name": subject.name},
            "books": [
                {
                    "id": b.pk,
                    "title": b.title,
                    "series": b.series,
                    "edition": b.edition,
                    "publisher": b.publisher,
                    "chapters": list(
                        b.lessons.filter(archived_at=None)
                        .order_by("number", "title")
                        .values_list("title", flat=True)
                    ),
                }
                for b in chosen
            ],
        }
    )


# --- Forgot password -------------------------------------------------------
# No email server is configured, so a reset link cannot be emailed.  The
# user sends a reset request here; the super admin verifies it, sets a new
# temporary password below, and replies on the contact given.  Passwords
# are never shown or emailed by the system.
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import PasswordResetRequest


def forgot_password(request):
    sent = False
    if request.method == "POST":
        identifier = request.POST.get("username_or_email", "").strip()[:150]
        contact = request.POST.get("contact", "").strip()[:150]
        if identifier and contact:
            PasswordResetRequest.objects.update_or_create(
                username_or_email=identifier,
                contact=contact,
                status=PasswordResetRequest.Status.NEW,
                defaults={
                    "school_name": request.POST.get("school_name", "").strip()[:150],
                    "note": request.POST.get("note", "").strip()[:1000],
                },
            )
            sent = True
        else:
            messages.error(request, "Please give your username or email, and a WhatsApp number or email we can reply on.")
    return render(request, "public/forgot_password.html", {"sent": sent})


@superadmin_only
def password_reset_requests(request):
    User = get_user_model()
    if request.method == "POST":
        req = get_object_or_404(PasswordResetRequest, pk=request.POST.get("id"))
        if request.POST.get("action") == "close":
            req.status = PasswordResetRequest.Status.CLOSED
            req.handled_at = timezone.now()
            req.save(update_fields=["status", "handled_at"])
            messages.success(request, "Reset request closed.")
        else:
            user = get_object_or_404(User, pk=request.POST.get("user_id"))
            new_password = request.POST.get("new_password", "")
            if len(new_password) < 8:
                messages.error(request, "New password must be at least 8 characters.")
            else:
                user.set_password(new_password)
                user.save(update_fields=["password"])
                req.status = PasswordResetRequest.Status.DONE
                req.handled_at = timezone.now()
                req.save(update_fields=["status", "handled_at"])
                messages.success(
                    request,
                    f"Password reset for {user.username}. Tell them the temporary "
                    f"password on {req.contact} and ask them to change it after logging in.",
                )
        return redirect("manage_password_resets")
    rows = []
    for req in PasswordResetRequest.objects.all()[:100]:
        candidates = User.objects.filter(
            Q(username__iexact=req.username_or_email) | Q(email__iexact=req.username_or_email)
        ).select_related("school")
        rows.append({"req": req, "candidates": candidates})
    return render(
        request,
        "superadmin/password_resets.html",
        {"title": "Password reset requests", "rows": rows},
    )


# TEMPORARY one-time backup export for Commander school (token-gated,
# removed in the same change that deletes the school). No passwords/hashes
# or file contents are included.
import secrets as _secrets
from django.apps import apps as _apps
from django.http import HttpResponseForbidden as _Forbidden

_BACKUP_TOKEN = "cmdr-7f3a9c51e8b24d6a91f0c3e57a2b8d40"
_SKIP = {"password", "token", "data", "content", "file_data", "blob"}


def _clean(obj):
    out = {}
    for f in obj._meta.get_fields():
        if getattr(f, "many_to_many", False):
            try:
                out[f.name] = [str(x) for x in getattr(obj, f.name).all()]
            except Exception:
                pass
            continue
        if not getattr(f, "concrete", False) or f.name in _SKIP:
            continue
        val = getattr(obj, f.attname, None)
        if f.is_relation and val is not None:
            try:
                out[f.name] = {"id": val, "label": str(getattr(obj, f.name))}
            except Exception:
                out[f.name] = val
        elif hasattr(val, "name") and not isinstance(val, (str, int, float, bool)):
            out[f.name] = getattr(val, "name", str(val))
        elif isinstance(val, (bytes, bytearray)):
            out[f.name] = f"<{len(val)} bytes omitted>"
        else:
            out[f.name] = str(val) if val is not None and not isinstance(val, (str, int, float, bool)) else val
    return out


def commander_backup(request):
    if not _secrets.compare_digest(request.GET.get("token", ""), _BACKUP_TOKEN):
        return _Forbidden("Forbidden")
    school = School.objects.filter(name__startswith="Commander Public").first()
    if school is None:
        return JsonResponse({"error": "Commander school not found"}, status=404)
    User = get_user_model()
    users = list(User.objects.filter(school=school))
    user_ids = [u.pk for u in users]
    assigned_ids = list(SchoolBook.objects.filter(school=school).values_list("book_id", flat=True))
    books = list(Book.objects.filter(Q(pk__in=assigned_ids) | Q(owner_school=school)).select_related("class_level", "subject").distinct())
    book_ids = [b.pk for b in books]
    from library.models import Lesson
    lessons = list(Lesson.objects.filter(book_id__in=book_ids).order_by("book_id", "number", "id"))
    lesson_ids = [x.pk for x in lessons]
    section = request.GET.get("section", "all")
    data = {}
    if section in ("all", "school"):
        data["school"] = _clean(school)
        if getattr(school, "plan_id", None):
            data["plan"] = _clean(school.plan)
    if section in ("all", "users"):
        data["users"] = [_clean(u) for u in users]
        data["teaching_assignments"] = [_clean(x) for x in TeachingAssignment.objects.filter(teacher_id__in=user_ids)]
    if section in ("all", "books"):
        data["assigned_book_ids"] = assigned_ids
        data["books"] = [_clean(b) for b in books]
        data["school_books"] = [_clean(x) for x in SchoolBook.objects.filter(school=school)]
    if section in ("all", "lessons"):
        data["lessons"] = [_clean(x) for x in lessons]
    if section in ("all", "related"):
        related = {}
        targets = {School: [school.pk], User: user_ids, Book: book_ids, Lesson: lesson_ids}
        # second pass targets (questions etc.) filled from first pass
        for _pass in range(2):
            for model in _apps.get_models():
                if model in (School, User, Book, Lesson) or model._meta.app_label in ("auth", "contenttypes", "sessions", "admin"):
                    continue
                for f in model._meta.get_fields():
                    if not getattr(f, "concrete", False) or getattr(f, "many_to_many", False):
                        continue
                    rm = getattr(f, "related_model", None)
                    if rm in targets and targets[rm]:
                        rows = list(model.objects.filter(**{f.attname + "__in": targets[rm]}))
                        if rows:
                            key = f"{model._meta.app_label}.{model.__name__}"
                            related[key] = [_clean(r) for r in rows]
                            targets.setdefault(model, [])
                            for r in rows:
                                if r.pk not in targets[model]:
                                    targets[model].append(r.pk)
        data["related"] = related
    return JsonResponse(data, json_dumps_params={"indent": 1})


# Backup export disabled after use (backup is in backups/ in the project).
def commander_backup(request):
    return _Forbidden("Forbidden")


# Temporary re-check of exact school/user fields before deletion.
def commander_backup(request):
    if not _secrets.compare_digest(request.GET.get("token", ""), _BACKUP_TOKEN):
        return _Forbidden("Forbidden")
    school = School.objects.filter(name__startswith="Commander Public").first()
    if school is None:
        return JsonResponse({"error": "not found"}, status=404)
    User = get_user_model()
    return JsonResponse({"school": _clean(school), "plan": _clean(school.plan) if getattr(school, "plan_id", None) else None, "users": [_clean(u) for u in User.objects.filter(school=school)]}, json_dumps_params={"indent": 1})


# Export disabled again after verifying exact backup details.
def commander_backup(request):
    return _Forbidden("Forbidden")
