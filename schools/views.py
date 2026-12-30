from django.contrib import messages
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import school_admin_only, school_staff
from accounts.auth import clear_failures
from accounts.models import User
from accounts.numbers import is_id
from accounts.once import first_time
from billing.services import PlanLimitError, check_limits
from learning.models import LessonProgress, QuizAttempt
from learning.services import class_progress
from library.access import visible_books, visible_lessons
from library.views_school import with_approval

from .forms import ImportForm, NewStudentForm, NewTeacherForm, StudentForm, TeacherForm
from .models import ClassLevel
from .services import StudentImportError, add_student, import_students, reset_pin


@school_staff
def school_home(request):
    user = request.user
    is_teacher = user.role == "teacher"
    books = visible_books(user)
    classes = ClassLevel.objects.filter(pk__in=books.values("class_level"))
    if not is_teacher:
        enrolled = user.school.users.filter(role="student", is_active=True).values("class_level")
        classes = ClassLevel.objects.filter(Q(pk__in=classes) | Q(pk__in=enrolled))
    classes = list(classes)
    chosen = next((c for c in classes if str(c.pk) == request.GET.get("class")), classes[0] if classes else None)
    rows = class_progress(user.school, chosen, books if is_teacher else None) if chosen else []
    return render(request, "school/overview.html", {
        "classes": classes, "chosen": chosen, "rows": rows,
        "average": round(sum(r["percent"] for r in rows) / len(rows)) if rows else 0,
        "on_track": sum(r["percent"] >= 80 for r in rows), "need_help": sum(r["percent"] < 60 for r in rows),
        "title": "Overview",
        "waiting": with_approval(visible_lessons(user), user.school).filter(approved=False).count(),
    })


@school_staff
def student_results(request, pk):
    student = get_object_or_404(_students(request), pk=pk)
    attempts = QuizAttempt.objects.filter(student=student).select_related("lesson__book__subject")
    progress = LessonProgress.objects.filter(student=student).select_related("lesson__book__subject")
    if request.user.role == "teacher":
        books = visible_books(request.user)
        attempts, progress = attempts.filter(lesson__book__in=books), progress.filter(lesson__book__in=books)
    return render(request, "school/results.html", {
        "title": student.display_name, "student": student, "attempts": attempts,
        "progress": progress.order_by("lesson__book__subject", "lesson__number"),
    })


# ---------- Students ----------
def _students(request):
    return User.objects.filter(school=request.user.school, role="student").select_related("class_level")


def _slips(request, pairs):
    login_address = request.build_absolute_uri(reverse("login")).split("://", 1)[1]
    return render(request, "school/slips.html", {
        "title": "Login slips", "pairs": pairs, "school": request.user.school, "login_address": login_address, "done_url": reverse("school_students"),
    })


def _already_added(request):
    messages.info(request, "This was already saved, so nothing was added twice. If you did not get the PINs, tick the students and print new login slips.")
    return redirect("school_students")


@school_admin_only
def students(request):
    qs = _students(request).order_by("class_level__number", "first_name", "local_username")
    cls, q, inactive = request.GET.get("class", ""), request.GET.get("q", "").strip(), request.GET.get("inactive") == "1"
    qs = qs.filter(is_active=not inactive)
    if is_id(cls):
        qs = qs.filter(class_level=cls)
    if q:
        qs = qs.filter(Q(first_name__icontains=q) | Q(local_username__icontains=q))
    return render(request, "school/students.html", {
        "title": "Students", "students": qs, "classes": ClassLevel.objects.all(), "cls": cls, "q": q, "inactive": inactive,
    })


@school_admin_only
def student_add(request):
    form = NewStudentForm(request.POST or None, school=request.user.school)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                if not first_time(request):
                    return _already_added(request)
                made = [add_student(request.user.school, d["name"], d["class_level"], d["username"])]
            return _slips(request, made)
        except PlanLimitError as exc:
            form.add_error(None, str(exc))
    return render(request, "superadmin/form.html", {"title": "Add a student", "form": form, "back": "/school/students/"})


@school_admin_only
def student_import(request):
    form, errors = ImportForm(request.POST or None, request.FILES or None), []
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if not first_time(request):
                    return _already_added(request)
                made = import_students(request.user.school, form.cleaned_data["file"])
            return _slips(request, made)
        except StudentImportError as exc:
            errors = exc.rows
    return render(request, "school/import.html", {"title": "Import students", "form": form, "errors": errors})


@school_admin_only
@require_POST
def student_slips(request):
    """New PINs for the ticked students, shown once for printing."""
    ids = [i for i in request.POST.getlist("ids") if is_id(i)]
    chosen = _students(request).filter(pk__in=ids, is_active=True).order_by("class_level__number", "first_name")
    if not chosen:
        messages.error(request, "Tick at least one student first.")
        return redirect("school_students")
    return _slips(request, [(s, reset_pin(s)) for s in chosen])


@school_admin_only
def student(request, pk):
    student = get_object_or_404(_students(request), pk=pk)
    form = StudentForm(initial={"name": student.first_name, "class_level": student.class_level})
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "pin":
            return _slips(request, [(student, reset_pin(student))])
        if action == "save":
            form = StudentForm(request.POST)
            if form.is_valid():
                student.first_name, student.class_level = form.cleaned_data["name"], form.cleaned_data["class_level"]
                student.save(update_fields=["first_name", "class_level"])
                messages.success(request, "Student saved.")
                return redirect("school_students")
        elif action in ("activate", "deactivate"):
            try:
                if action == "activate" and not student.is_active:
                    check_limits(student.school, add_students=1)
                student.is_active = action == "activate"
                student.save(update_fields=["is_active"])
                messages.success(request, "Student can log in again." if student.is_active else "Student removed. Their results are kept.")
            except PlanLimitError as exc:
                messages.error(request, str(exc))
            return redirect("school_students")
        else:
            return HttpResponseBadRequest("Unknown action")
    return render(request, "school/person.html", {"title": student.display_name, "person": student, "form": form, "back": "/school/students/"})


# ---------- Teachers ----------
@school_admin_only
def teachers(request):
    people = request.user.school.users.filter(role="teacher").prefetch_related("teaching__class_level", "teaching__subject")
    return render(request, "school/teachers.html", {"title": "Teachers", "teachers": people.order_by("-is_active", "first_name")})


@school_admin_only
def teacher_new(request):
    form = NewTeacherForm(request.POST or None, school=request.user.school)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            teacher = User.objects.create_user(username=d["username"], password=d["password"], first_name=d["name"],
                                               role="teacher", school=request.user.school, must_change_password=True)
            form.save_teaching(teacher)
        messages.success(request, f"Teacher added. They log in as {teacher.username} without a school code.")
        return redirect("school_teachers")
    return render(request, "superadmin/form.html", {"title": "Add a teacher", "form": form, "back": "/school/teachers/"})


@school_admin_only
def teacher(request, pk):
    school = request.user.school
    teacher = get_object_or_404(User, pk=pk, school=school, role="teacher")
    form = TeacherForm(school=school, initial={
        "name": teacher.first_name, "teaching": [f"{t.class_level_id}-{t.subject_id}" for t in teacher.teaching.all()],
    })
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save":
            form = TeacherForm(request.POST, school=school)
            if form.is_valid():
                with transaction.atomic():
                    teacher.first_name = form.cleaned_data["name"]
                    teacher.save(update_fields=["first_name"])
                    form.save_teaching(teacher)
                messages.success(request, "Teacher saved.")
                return redirect("school_teachers")
        elif action == "password":
            try:
                validate_password(request.POST.get("password", ""), teacher)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
                return redirect("school_teacher", pk)
            teacher.set_password(request.POST["password"])
            teacher.must_change_password = True
            teacher.save()
            clear_failures(teacher)
            messages.success(request, "New password set.")
            return redirect("school_teachers")
        elif action in ("activate", "deactivate"):
            teacher.is_active = action == "activate"
            teacher.save(update_fields=["is_active"])
            messages.success(request, "Teacher can log in again." if teacher.is_active else "Teacher removed.")
            return redirect("school_teachers")
        else:
            return HttpResponseBadRequest("Unknown action")
    return render(request, "school/person.html", {"title": teacher.display_name, "person": teacher, "form": form, "back": "/school/teachers/"})
