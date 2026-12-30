import calendar
import datetime

from django.db import transaction
from django.utils import timezone

from schools.models import School

from .models import Payment


class PlanLimitError(Exception):
    """The message is shown to the user."""


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def check_limits(school, *, add_students=0, books=None):
    """Raise PlanLimitError if the school would go over its plan. books is the full list the school would have."""
    plan = school.plan
    if add_students and plan.max_students is not None:
        School.objects.select_for_update().get(pk=school.pk)  # two imports at once cannot both use the last places
        left = max(0, plan.max_students - school.users.filter(role="student", is_active=True).count())
        if add_students > left:
            raise PlanLimitError(
                f"The {plan} plan allows {plan.max_students} students and you have {_plural(left, 'place', 'places')} left."
            )
    if books is not None:
        if plan.max_classes is not None and len({b.class_level_id for b in books}) > plan.max_classes:
            raise PlanLimitError(f"The {plan} plan allows books for {_plural(plan.max_classes, 'class', 'classes')} only.")
        if plan.max_subjects is not None and len({b.subject_id for b in books}) > plan.max_subjects:
            raise PlanLimitError(f"The {plan} plan allows {_plural(plan.max_subjects, 'subject', 'subjects')} only.")


@transaction.atomic
def assign_books(school, books):
    """Make these exactly the school's books. Files and results of removed books are kept."""
    books = list(books)
    for book in books:
        if book.owner_school_id not in (None, school.pk):
            raise PlanLimitError(f"{book} belongs to another school.")
    check_limits(school, books=books)
    school.books.set(books)


GRACE_DAYS = 3


def access_state(school, today=None):
    """"active" up to and including paid_until, then 3 days of "grace", then "expired"."""
    late = ((today or timezone.localdate()) - school.paid_until).days
    return "active" if late <= 0 else "grace" if late <= GRACE_DAYS else "expired"


def add_months(start, months):
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return datetime.date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1]))


def _review(payment, reviewer, status, reason=""):
    """Lock and decide a payment. Return it, or None if someone already decided."""
    locked = Payment.objects.select_for_update().get(pk=payment.pk)
    if locked.status != Payment.Status.PENDING:
        return None
    locked.status, locked.reason, locked.reviewed_by, locked.reviewed_at = status, reason, reviewer, timezone.now()
    locked.save()
    return locked


@transaction.atomic
def approve_payment(payment, reviewer):
    locked = _review(payment, reviewer, Payment.Status.APPROVED)
    if locked is None:
        return
    school = School.objects.select_for_update().get(pk=locked.school_id)
    school.paid_until = add_months(max(timezone.localdate(), school.paid_until), locked.months)
    school.plan = locked.plan
    if school.status == School.Status.TRIAL:
        school.status = School.Status.ACTIVE
    school.save(update_fields=["paid_until", "plan", "status"])


@transaction.atomic
def reject_payment(payment, reviewer, reason):
    _review(payment, reviewer, Payment.Status.REJECTED, reason)
