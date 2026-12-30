from django.contrib import messages
from django.db.models import Count, Exists, OuterRef, Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import school_staff
from accounts.numbers import is_id

from .access import visible_books, visible_lessons
from .models import LessonApproval
from .services import approve_lessons


def with_approval(lessons, school):
    return lessons.annotate(approved=Exists(LessonApproval.objects.filter(lesson=OuterRef("pk"), school=school)))


@school_staff
def library(request):
    counts = {}
    for book_id, approved in with_approval(visible_lessons(request.user), request.user.school).values_list("book_id", "approved"):
        total, done = counts.get(book_id, (0, 0))
        counts[book_id] = (total + 1, done + approved)
    groups = {}
    for b in visible_books(request.user).select_related("class_level", "subject"):
        b.total, b.done = counts.get(b.pk, (0, 0))
        groups.setdefault(b.class_level, []).append(b)
    return render(request, "school/library.html", {"title": "Library", "groups": groups.items()})


@school_staff
def book(request, pk):
    user = request.user
    book = get_object_or_404(visible_books(user).select_related("class_level", "subject"), pk=pk)
    lessons = visible_lessons(user).filter(book=book)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "approve_all":
            n = approve_lessons(user, lessons)
            messages.success(request, f"{n} lesson{'' if n == 1 else 's'} opened for students.")
        elif action in ("approve", "hide"):
            if not is_id(request.POST.get("id", "")):
                raise Http404
            lesson = get_object_or_404(lessons, pk=request.POST["id"])
            if action == "approve":
                approve_lessons(user, [lesson])
                messages.success(request, f"{lesson.title} is open for students.")
            else:
                LessonApproval.objects.filter(school=user.school, lesson=lesson).delete()
                messages.success(request, f"{lesson.title} is hidden from students.")
        else:
            return HttpResponseBadRequest("Unknown action")
        return redirect("school_book", pk)

    def count(path, owner):
        return Count(path, filter=Q(**{f"{owner}__owner_school": None}) | Q(**{f"{owner}__owner_school": user.school}), distinct=True)

    rows = with_approval(lessons, user.school).annotate(
        n_videos=count("videos", "videos"), n_pdfs=count("pdfs", "pdfs"), n_questions=count("quizzes__questions", "quizzes")
    )
    return render(request, "school/book.html", {
        "title": book.title, "book": book, "lessons": rows, "waiting": sum(not x.approved for x in rows),
    })
