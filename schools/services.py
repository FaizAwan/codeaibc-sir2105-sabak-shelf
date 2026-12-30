import csv
import datetime
import io
import re
import secrets

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from accounts.auth import clear_failures
from accounts.hashers import PinHasher
from accounts.models import User
from billing.services import PlanLimitError, check_limits

from .models import ClassLevel, School

PILOT_DAYS = 30


@transaction.atomic
def create_school(data, admin_username, admin_password):
    """data: name, code, city, whatsapp, plan and optionally logo."""
    school = School.objects.create(**data, paid_until=timezone.localdate() + datetime.timedelta(days=PILOT_DAYS))
    User.objects.create_user(
        username=admin_username, password=admin_password, role=User.Role.SCHOOL_ADMIN, school=school, must_change_password=True
    )
    return school


# ---------- Students ----------
USERNAME = re.compile(r"[a-z0-9._-]{2,40}")
MAX_IMPORT = 1000
UNREADABLE = "This file cannot be read. In Excel choose Save As, then CSV UTF-8."


class StudentImportError(Exception):
    """rows: (line number in the file, problem). Line 0 means the whole file."""

    def __init__(self, rows):
        self.rows = rows
        super().__init__("; ".join(f"Line {n}: {m}" if n else m for n, m in rows))


def new_pin():
    return f"{secrets.randbelow(1_000_000):06d}"


def _taken(school):
    return set(school.users.filter(role="student").values_list("local_username", flat=True))


def _username_from(name, taken):
    base = ".".join(re.findall(r"[a-z0-9]+", name.lower()))[:36] or "student"
    if len(base) < 2:
        base = f"student.{base}"
    candidate, n = base, 1
    while candidate in taken:
        n += 1
        candidate = f"{base}{n}"
    return candidate


def _build(school, name, class_level, local):
    pin = new_pin()
    user = User(
        username=f"{school.code}/{local}", local_username=local, first_name=name, role=User.Role.STUDENT, school=school,
        class_level=class_level, password=make_password(pin, hasher=PinHasher()),
    )
    return user, pin


@transaction.atomic
def add_student(school, name, class_level, local_username=""):
    """Return (student, PIN). The PIN cannot be read again later."""
    check_limits(school, add_students=1)
    user, pin = _build(school, name, class_level, local_username or _username_from(name, _taken(school)))
    user.save()
    return user, pin


def reset_pin(student):
    pin = new_pin()
    student.password = make_password(pin, hasher=PinHasher())
    student.save(update_fields=["password"])
    clear_failures(student)
    return pin


def _read_rows(file):
    if file.size > 2 * 1024 * 1024:
        raise StudentImportError([(0, "This file is too big for a student list.")])
    raw = file.read()
    try:
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        raise StudentImportError([(0, UNREADABLE)]) from None
    if "\0" in text:
        raise StudentImportError([(0, UNREADABLE)])
    first = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=first.count)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error:
        raise StudentImportError([(0, "This file has a quote mark (\") that is never closed. Please remove it and try again.")]) from None
    header = [h.strip().lower() for h in rows[0]] if rows else []
    if "name" not in header or "class" not in header:
        raise StudentImportError([(0, "The first line must be: name,class,username")])
    for line, row in enumerate(rows[1:], 2):
        if any(c.strip() for c in row):
            yield line, {h: (row[i].strip() if i < len(row) else "") for i, h in enumerate(header)}


@transaction.atomic
def import_students(school, file):
    """Add every student in the file, or none. Return [(student, PIN)]."""
    classes = {c.number: c for c in ClassLevel.objects.all()}
    taken, errors, ready = _taken(school), [], []
    for line, row in _read_rows(file):
        name, local = row["name"], row.get("username", "").lower()
        number = re.fullmatch(r"(?:class|grade)?\s*(\d{1,2})", row["class"].lower())
        class_level = classes.get(int(number[1])) if number else None
        if not name or len(name) > 150:
            errors.append((line, "The name is missing or too long."))
        elif class_level is None:
            errors.append((line, f'Class "{row["class"]}" does not exist.'))
        elif local and not USERNAME.fullmatch(local):
            errors.append((line, f'Username "{local}" may only have letters, numbers, dots and dashes.'))
        elif local in taken:
            errors.append((line, f'Username "{local}" is already used.'))
        else:
            if local:
                taken.add(local)
            ready.append((name, class_level, local))
    if errors:
        raise StudentImportError(errors)
    if not ready:
        raise StudentImportError([(0, "There are no students in this file.")])
    if len(ready) > MAX_IMPORT:
        raise StudentImportError([(0, f"Please import at most {MAX_IMPORT} students at a time.")])
    try:
        check_limits(school, add_students=len(ready))
    except PlanLimitError as exc:
        raise StudentImportError([(0, str(exc))]) from None
    made = []
    for name, class_level, local in ready:
        if not local:
            local = _username_from(name, taken)
            taken.add(local)
        made.append(_build(school, name, class_level, local))
    User.objects.bulk_create([u for u, _ in made])
    return made
