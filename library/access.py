"""The only place that decides what a user may see. The school always comes from the user."""
from django.db.models import Exists, OuterRef, Q

from schools.models import TeachingAssignment

from .models import Book, Lesson, LessonApproval, SchoolBook


def _shared_or_own(user):
    return Q(owner_school=None) | Q(owner_school=user.school_id)


def visible_books(user):
    books = Book.objects.filter(archived_at=None)
    if not user.is_authenticated:
        return books.none()
    if user.role == "superadmin":
        return books
    books = books.filter(_shared_or_own(user)).filter(
        Exists(SchoolBook.objects.filter(book=OuterRef("pk"), school=user.school_id))
    )
    if user.role == "school_admin":
        return books
    if user.role == "teacher":
        return books.filter(Exists(TeachingAssignment.objects.filter(
            teacher=user, class_level=OuterRef("class_level"), subject=OuterRef("subject")
        )))
    if user.role == "student":
        return books.filter(class_level=user.class_level_id)
    return books.none()


def visible_lessons(user):
    lessons = Lesson.objects.filter(archived_at=None, book__in=visible_books(user))
    if user.is_authenticated and user.role == "student":
        lessons = lessons.filter(Exists(LessonApproval.objects.filter(lesson=OuterRef("pk"), school=user.school_id)))
    return lessons


def visible_items(user, model):
    """model is LessonVideo, LessonPdf or Quiz."""
    items = model.objects.filter(lesson__in=visible_lessons(user))
    if user.is_authenticated and user.role == "superadmin":
        return items
    return items.filter(_shared_or_own(user)) if user.is_authenticated else items.none()


def can_manage(user, book):
    return user.is_authenticated and user.role != "student" and visible_books(user).filter(pk=book.pk).exists()
