from django.db.models import Count, F
from django.utils import timezone

from accounts.models import User
from library.access import visible_items, visible_lessons
from library.models import Quiz

from .models import LessonProgress, QuizAttempt


class IncompleteQuiz(Exception):
    def __init__(self, missing):
        self.missing = missing  # question numbers, starting at 1
        super().__init__(missing)


def student_quizzes(student):
    """Quizzes the student may take. A quiz without questions does not count."""
    return visible_items(student, Quiz).filter(questions__isnull=False).distinct()


def submit_quiz(student, quiz, answers, token):
    """answers: {question id: option id}. Sending the same token again returns the first attempt."""
    rows, missing = [], []
    for number, question in enumerate(quiz.questions.prefetch_related("options"), 1):
        chosen = next((o for o in question.options.all() if o.pk == answers.get(question.pk)), None)
        if chosen is None:
            missing.append(number)
        else:
            rows.append({"question": question.text, "answer": chosen.text, "ok": chosen.is_correct})
    if missing or not rows:
        raise IncompleteQuiz(missing)
    attempt, _ = QuizAttempt.objects.get_or_create(student=student, token=token, defaults={
        "quiz": quiz, "lesson": quiz.lesson, "answers": rows, "score": sum(r["ok"] for r in rows), "total": len(rows),
    })
    return attempt


def record(student, lesson, **changes):
    """Note that the student opened the lesson, and anything else in changes."""
    LessonProgress.objects.update_or_create(student=student, lesson=lesson, defaults=changes)


def finish_lesson(student, lesson):
    """Mark as finished. False until every quiz of the lesson is passed at 50% or more."""
    passed = QuizAttempt.objects.filter(student=student, score__gte=F("total") / 2.0).values("quiz")
    if student_quizzes(student).filter(lesson=lesson).exclude(pk__in=passed.exclude(quiz=None)).exists():
        return False
    progress, _ = LessonProgress.objects.get_or_create(student=student, lesson=lesson)
    if progress.completed_at is None:
        progress.completed_at = timezone.now()
        progress.save(update_fields=["completed_at"])
    return True


def _percent(done, total):
    return round(done * 100 / total) if total else 0


def progress_percent(student, books=None):
    lessons = visible_lessons(student)
    if books is not None:
        lessons = lessons.filter(book__in=books)
    return _percent(lessons.filter(progress__student=student, progress__completed_at__isnull=False).count(), lessons.count())


def progress_label(percent):
    return "On track" if percent >= 80 else "Keep going" if percent >= 60 else "Needs help"


def class_progress(school, class_level, books=None):
    """One row per active student. books limits the lessons that count, for a subject teacher."""
    students = list(User.objects.filter(school=school, role="student", class_level=class_level, is_active=True).order_by("first_name", "local_username"))
    if not students:
        return []
    lessons = visible_lessons(students[0])  # the same for everyone in this class and school
    if books is not None:
        lessons = lessons.filter(book__in=books)
    total = lessons.count()
    done = dict(LessonProgress.objects.filter(student__in=students, lesson__in=lessons, completed_at__isnull=False)
                .values_list("student").annotate(n=Count("pk")))
    rows = []
    for s in students:
        percent = _percent(done.get(s.pk, 0), total)
        rows.append({"student": s, "percent": percent, "label": progress_label(percent)})
    return rows
