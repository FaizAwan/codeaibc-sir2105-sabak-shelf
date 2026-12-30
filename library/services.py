import re

from django.db import transaction
from django.db.models import Max

from .models import Lesson, LessonApproval, LessonPdf, LessonVideo, Option, Question, Quiz

# "1. Plants", "2) Water", "3 - Air", "Chapter 5: Light"; but not "100 years of Pakistan" or "3-D shapes".
PREFIX = re.compile(r"^\s*(?:(?:chapter|unit|lesson|ch)\.?\s*)?\d{1,3}\s*(?:[.)](?!\d)\s*|[:\-–—]\s+)", re.I)


MAX_NUMBER = 32767  # the largest lesson number the database column holds


class TooManyLessons(Exception):
    pass


@transaction.atomic
def create_lessons(book, text):
    """One lesson per non-empty line, numbered after the last lesson."""
    last = book.lessons.filter(archived_at=None).aggregate(n=Max("number"))["n"] or 0
    titles = [t for t in (PREFIX.sub("", line).strip()[:200] for line in text.splitlines()) if t]
    if last + len(titles) > MAX_NUMBER:
        raise TooManyLessons(f"The last lesson has number {last}, so no more fit after it. Give that lesson a smaller number first.")
    Lesson.objects.bulk_create([Lesson(book=book, number=last + i, title=t) for i, t in enumerate(titles, 1)])
    return len(titles)


def _copy(obj, **changes):
    values = {f.attname: getattr(obj, f.attname) for f in obj._meta.concrete_fields if not f.primary_key}
    return type(obj)(**{**values, **changes})


@transaction.atomic
def duplicate_book(book, edition):
    """Copy a book with its shared content. Nothing that belongs to a school is copied."""
    new = _copy(book, edition=edition, archived_at=None)
    new.save()
    for lesson in book.lessons.filter(archived_at=None):
        new_lesson = _copy(lesson, book_id=new.pk)
        new_lesson.save()
        for model in (LessonVideo, LessonPdf):
            for item in model.objects.filter(lesson=lesson, owner_school=None):
                _copy(item, lesson_id=new_lesson.pk).save()  # a PDF copy points at the same stored file
        for quiz in Quiz.objects.filter(lesson=lesson, owner_school=None):
            new_quiz = Quiz.objects.create(lesson=new_lesson)
            for question in quiz.questions.all():
                new_question = _copy(question, quiz_id=new_quiz.pk)
                new_question.save()
                Option.objects.bulk_create([_copy(o, question_id=new_question.pk) for o in question.options.all()])
    return new


def delete_pdf(pdf):
    """Remove the row, and the stored file once no other lesson uses it."""
    name, storage = pdf.file.name, pdf.file.storage
    pdf.delete()
    if not LessonPdf.objects.filter(file=name).exists():
        transaction.on_commit(lambda: storage.delete(name))


def move(item, siblings, step):
    """Move one place up (-1) or down (+1) among its siblings."""
    items = list(siblings)
    i = next(n for n, x in enumerate(items) if x.pk == item.pk)
    j = i + step
    if 0 <= j < len(items):
        items[i], items[j] = items[j], items[i]
    for n, x in enumerate(items):
        type(x).objects.filter(pk=x.pk).update(order=n)


@transaction.atomic
def save_question(lesson, owner, text, options, correct, question=None):
    """options: non-empty texts; correct: index into options."""
    if question is None:
        quiz, _ = Quiz.objects.get_or_create(lesson=lesson, owner_school=owner)
        last = quiz.questions.aggregate(n=Max("order"))["n"] or 0
        question = Question(quiz=quiz, order=last + 1)
    question.text = text
    question.save()
    question.options.all().delete()
    Option.objects.bulk_create(
        [Option(question=question, text=t, is_correct=i == correct, order=i) for i, t in enumerate(options)]
    )
    return question


def approve_lessons(user, lessons):
    """Open lessons to the students of the user's school. Return how many were newly approved."""
    done = set(LessonApproval.objects.filter(school=user.school).values_list("lesson_id", flat=True))
    new = [x for x in lessons if x.pk not in done]
    LessonApproval.objects.bulk_create(
        [LessonApproval(school=user.school, lesson=x, approved_by=user) for x in new], ignore_conflicts=True
    )
    return len(new)
