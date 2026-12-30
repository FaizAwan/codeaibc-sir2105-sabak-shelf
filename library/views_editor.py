"""Lesson editor used by the super admin, school admins and teachers."""
from django.contrib import messages
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.numbers import is_id

from .access import visible_items, visible_lessons
from .forms import LessonForm, PdfForm, QuestionForm, VideoForm
from .models import LessonPdf, LessonVideo, Question, Quiz
from .services import delete_pdf, move, save_question


def _editable(user, lesson, model, pk):
    """An item this user may change: staff only their own school's, the super admin everything."""
    if not is_id(str(pk)):
        raise Http404
    prefix = "quiz__" if model is Question else ""
    where = {f"{prefix}lesson": lesson}
    if user.role != "superadmin":
        where[f"{prefix}owner_school"] = user.school
    return get_object_or_404(model, pk=pk, **where)


def _question_initial(question):
    initial = {"text": question.text}
    for i, option in enumerate(question.options.all(), 1):
        initial[f"option{i}"] = option.text
        if option.is_correct:
            initial["correct"] = i
    return initial


@role_required("superadmin", "school_admin", "teacher")
def lesson_editor(request, pk):
    user = request.user
    lesson = get_object_or_404(visible_lessons(user).select_related("book__class_level", "book__subject"), pk=pk)
    kw = {"user": user, "lesson": lesson}
    forms = {"video_form": VideoForm(**kw), "pdf_form": PdfForm(**kw), "question_form": QuestionForm(**kw),
             "lesson_form": LessonForm(instance=lesson)}
    heading, editing = str(lesson), None

    if request.method == "POST":
        action, item_id = request.POST.get("action"), request.POST.get("id", "")
        done = None
        if action == "video_add":
            form = forms["video_form"] = VideoForm(request.POST, **kw)
            if form.is_valid():
                d = form.cleaned_data
                LessonVideo.objects.create(lesson=lesson, title=d["title"], youtube_id=d["url"], minutes=d["minutes"],
                                           order=lesson.videos.count(), owner_school=form.owner)
                done = "Video added."
        elif action == "pdf_add":
            form = forms["pdf_form"] = PdfForm(request.POST, request.FILES, **kw)
            if form.is_valid():
                d = form.cleaned_data
                LessonPdf.objects.create(lesson=lesson, title=d["title"], kind=d["kind"], file=d["file"],
                                         can_download=d["can_download"], order=lesson.pdfs.count(), owner_school=form.owner)
                done = "PDF added."
        elif action in ("question_add", "question_save"):
            editing = _editable(user, lesson, Question, item_id) if action == "question_save" else None
            form = forms["question_form"] = QuestionForm(request.POST, **kw)
            if form.is_valid():
                d = form.cleaned_data
                save_question(lesson, form.owner, d["text"], d["options"], d["correct_index"], editing)
                done = "Question saved."
        elif action == "question_delete":
            question = _editable(user, lesson, Question, item_id)
            quiz = question.quiz
            question.delete()
            if not quiz.questions.exists():
                quiz.delete()
            done = "Question deleted."
        elif action in ("video_delete", "video_up", "video_down"):
            video = _editable(user, lesson, LessonVideo, item_id)
            if action == "video_delete":
                video.delete()
                done = "Video removed."
            else:
                move(video, lesson.videos.all(), -1 if action == "video_up" else 1)
                done = "Order saved."
        elif action in ("pdf_delete", "pdf_up", "pdf_down"):
            pdf = _editable(user, lesson, LessonPdf, item_id)
            if action == "pdf_delete":
                delete_pdf(pdf)
                done = "PDF removed."
            else:
                move(pdf, lesson.pdfs.all(), -1 if action == "pdf_up" else 1)
                done = "Order saved."
        elif action == "lesson_save" and user.role == "superadmin":
            form = forms["lesson_form"] = LessonForm(request.POST, instance=lesson)
            if form.is_valid():
                form.save()
                done = "Lesson saved."
        else:
            return HttpResponseBadRequest("Unknown action")
        if done:
            messages.success(request, done)
            return redirect("lesson_editor", lesson.pk)
    elif request.GET.get("edit"):
        editing = _editable(user, lesson, Question, request.GET["edit"])
        forms["question_form"] = QuestionForm(initial=_question_initial(editing), **kw)

    def rows(model):
        items = visible_items(user, model).filter(lesson=lesson).select_related("owner_school")
        return [(i, user.role == "superadmin" or i.owner_school_id == user.school_id) for i in items]

    return render(request, "editor.html", {
        **forms, "lesson": lesson, "book": lesson.book, "editing": editing, "title": heading,
        "videos": rows(LessonVideo), "pdfs": rows(LessonPdf), "quizzes": rows(Quiz),
    })
