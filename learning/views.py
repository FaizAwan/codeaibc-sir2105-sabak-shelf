import uuid

from django.contrib import messages
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import student_only
from accounts.numbers import is_id
from library.access import visible_books, visible_lessons

from .models import LessonProgress, QuizAttempt
from .services import IncompleteQuiz, finish_lesson, progress_percent, record, student_quizzes, submit_quiz


def _mine(manager, school):
    """Shared items and this school's own ones."""
    return [x for x in manager.all() if x.owner_school_id in (None, school.pk)]


@student_only
def home(request):
    books = list(visible_books(request.user).select_related("subject"))
    for b in books:
        b.percent = progress_percent(request.user, [b])
    return render(request, "student/home.html", {
        "title": "My subjects", "books": books, "percent": progress_percent(request.user),
    })


@student_only
def book(request, pk):
    user = request.user
    book = get_object_or_404(visible_books(user).select_related("subject"), pk=pk)
    lessons = list(visible_lessons(user).filter(book=book).prefetch_related("videos", "pdfs"))
    done = set(LessonProgress.objects.filter(student=user, completed_at__isnull=False).values_list("lesson_id", flat=True))
    with_quiz = set(student_quizzes(user).values_list("lesson_id", flat=True))
    for x in lessons:
        x.done, x.has_quiz = x.pk in done, x.pk in with_quiz
        x.has_video, x.has_pdf = bool(_mine(x.videos, user.school)), bool(_mine(x.pdfs, user.school))
    return render(request, "student/book.html", {"title": book.subject.name, "book": book, "lessons": lessons})


@student_only
def lesson(request, pk):
    user = request.user
    lesson = get_object_or_404(visible_lessons(user).select_related("book__subject"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "video_done":
            record(user, lesson, video_done=True)
            return HttpResponse(status=204)
        if action != "finish":
            return HttpResponseBadRequest("Unknown action")
        if finish_lesson(user, lesson):
            messages.success(request, "Shabash! This lesson is finished.")
            return redirect("learn_book", lesson.book_id)
        messages.warning(request, "Pass the quiz first (half the answers right), then mark the lesson as finished.")
        return redirect("learn_lesson", pk)
    record(user, lesson)
    quizzes = list(student_quizzes(user).filter(lesson=lesson).prefetch_related("questions"))
    for q in quizzes:
        q.best = max(QuizAttempt.objects.filter(student=user, quiz=q), key=lambda a: a.percent, default=None)
    return render(request, "student/lesson.html", {
        "title": lesson.title, "lesson": lesson, "videos": _mine(lesson.videos, user.school), "pdfs": _mine(lesson.pdfs, user.school),
        "quizzes": quizzes, "progress": LessonProgress.objects.get(student=user, lesson=lesson),
    })


@student_only
def quiz(request, pk):
    quiz = get_object_or_404(student_quizzes(request.user).select_related("lesson__book"), pk=pk)
    questions = list(quiz.questions.prefetch_related("options"))
    token, error = uuid.uuid4(), None
    if request.method == "POST":
        try:
            token = uuid.UUID(request.POST.get("token", ""))
        except ValueError:
            return HttpResponseBadRequest("Bad token")
        chosen = {q.pk: request.POST.get(f"q{q.pk}", "") for q in questions}
        chosen = {k: int(v) for k, v in chosen.items() if is_id(v)}
        try:
            return redirect("learn_result", submit_quiz(request.user, quiz, chosen, token).pk)
        except IncompleteQuiz as exc:
            numbers = ", ".join(map(str, exc.missing))
            error = f"Please answer question{'' if len(exc.missing) == 1 else 's'} {numbers}."
            for q in questions:
                q.chosen = chosen.get(q.pk)
    return render(request, "student/quiz.html", {
        "title": f"Quiz: {quiz.lesson.title}", "quiz": quiz, "questions": questions, "token": token, "error": error,
    })


@student_only
def results(request):
    attempts = QuizAttempt.objects.filter(student=request.user).select_related("lesson__book__subject")
    return render(request, "student/results.html", {"title": "My results", "attempts": attempts})


@student_only
def result(request, pk):
    attempt = get_object_or_404(QuizAttempt.objects.select_related("lesson"), pk=pk, student=request.user)
    return render(request, "student/result.html", {
        "title": "Quiz result", "attempt": attempt, "open": visible_lessons(request.user).filter(pk=attempt.lesson_id).exists(),
    })
