from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import superadmin_only
from accounts.numbers import is_id
from accounts.once import first_time
from schools.models import ClassLevel, Subject

from .forms import BookForm, ClassForm, SubjectForm
from .models import Book
from .services import TooManyLessons, create_lessons, duplicate_book


@superadmin_only
def books(request):
    archived = request.GET.get("archived") == "1"
    qs = Book.objects.filter(archived_at__isnull=not archived).select_related("class_level", "subject", "owner_school").annotate(
        n_lessons=Count("lessons", filter=Q(lessons__archived_at=None), distinct=True), n_schools=Count("schools", distinct=True)
    )
    cls, subject = request.GET.get("class", ""), request.GET.get("subject", "")
    if is_id(cls):
        qs = qs.filter(class_level=cls)
    if is_id(subject):
        qs = qs.filter(subject=subject)
    return render(request, "superadmin/books.html", {
        "title": "Books", "books": qs, "archived": archived, "cls": cls, "subject": subject,
        "classes": ClassLevel.objects.all(), "subjects": Subject.objects.all(),
    })


@superadmin_only
def book_form(request, pk=None):
    book = get_object_or_404(Book, pk=pk) if pk else None
    form = BookForm(request.POST or None, request.FILES or None, instance=book)
    if request.method == "POST" and form.is_valid():
        book = form.save()
        messages.success(request, "Book saved.")
        return redirect("manage_book", book.pk)
    return render(request, "superadmin/form.html", {
        "title": "Edit book" if pk else "Add a book", "form": form,
        "back": f"/manage/books/{pk}/" if pk else "/manage/books/",
    })


@superadmin_only
def book(request, pk):
    book = get_object_or_404(Book.objects.select_related("class_level", "subject", "owner_school"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "lessons_add":
            try:
                with transaction.atomic():
                    n = create_lessons(book, request.POST.get("titles", "")) if first_time(request) else None
            except TooManyLessons as exc:
                messages.error(request, str(exc))
                return redirect("manage_book", book.pk)
            if n is None:
                messages.info(request, "These lessons were already added.")
            elif n:
                messages.success(request, f"{n} lesson{'' if n == 1 else 's'} added.")
            else:
                messages.error(request, "Write at least one chapter name.")
        elif action in ("archive", "restore"):
            book.archived_at = timezone.now() if action == "archive" else None
            book.save(update_fields=["archived_at"])
            messages.success(request, "Book archived. Schools can no longer see it." if book.archived_at else "Book restored.")
        elif action in ("lesson_archive", "lesson_restore") and is_id(request.POST.get("id", "")):
            lesson = get_object_or_404(book.lessons, pk=request.POST["id"])
            lesson.archived_at = timezone.now() if action == "lesson_archive" else None
            lesson.save(update_fields=["archived_at"])
            messages.success(request, "Lesson archived." if lesson.archived_at else "Lesson restored.")
        elif action == "duplicate":
            edition = request.POST.get("edition", "").strip()[:60]
            if edition and not first_time(request):
                messages.info(request, "This copy was already made.")
                return redirect("manage_books")
            if edition:
                new = duplicate_book(book, edition)
                messages.success(request, "Copy made. Shared videos, PDFs and quizzes were copied too.")
                return redirect("manage_book", new.pk)
            messages.error(request, "Write the new edition first.")
        else:
            return HttpResponseBadRequest("Unknown action")
        return redirect("manage_book", book.pk)
    lessons = book.lessons.annotate(
        n_videos=Count("videos", distinct=True), n_pdfs=Count("pdfs", distinct=True),
        n_questions=Count("quizzes__questions", distinct=True),
    )
    return render(request, "superadmin/book.html", {
        "title": book.title, "book": book, "lessons": lessons.filter(archived_at=None),
        "archived_lessons": lessons.exclude(archived_at=None), "schools": book.schools.all(),
    })


@superadmin_only
def lists(request):
    forms = {"class": ClassForm(), "subject": SubjectForm()}
    if request.method == "POST":
        kind = request.POST.get("action")
        if kind not in forms:
            return HttpResponseBadRequest("Unknown action")
        form = forms[kind] = type(forms[kind])(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Saved.")
            return redirect("manage_lists")
    return render(request, "superadmin/lists.html", {
        "title": "Classes and subjects", "class_form": forms["class"], "subject_form": forms["subject"],
        "classes": ClassLevel.objects.all(), "subjects": Subject.objects.all(),
    })
