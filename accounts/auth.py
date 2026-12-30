from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from .models import LoginFailure, User

WINDOW = timedelta(minutes=15)
MAX_HERE = 5  # one account from one address
# One account from all addresses together. A 6-digit PIN needs the lower number. Staff have real
# passwords, and a low number would let a stranger keep them locked out.
MAX_STUDENT = 20
MAX_STAFF = 100
MAX_PER_IP = 300  # a whole school shares one address


class TooManyTries(Exception):
    pass


def client_ip(request):
    if settings.TRUST_PROXY:
        # nginx appends the real address last; earlier entries can be forged.
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1].strip()
        if forwarded:
            return forwarded
    return request.META.get("REMOTE_ADDR", "")


def login_user(request, identifier, secret, school_code=""):
    """Return the user or None. Raises TooManyTries while the name or address is blocked."""
    username = identifier.strip().lower()
    if school_code.strip():
        username = f"{school_code.strip().lower()}/{username}"
    everywhere, ip = _key(username), client_ip(request)
    here, address = f"{everywhere}|{ip}"[:200], f"ip:{ip}"[:200]
    with transaction.atomic():
        # One try at a time for each account, so tries sent together are all counted.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [everywhere])
        recent = LoginFailure.objects.filter(created_at__gte=timezone.now() - WINDOW)
        limits = {here: MAX_HERE, everywhere: MAX_STUDENT if "/" in username else MAX_STAFF, address: MAX_PER_IP}
        if any(recent.filter(key=key).count() >= most for key, most in limits.items()):
            raise TooManyTries
        user = authenticate(request, username=username, password=secret)
        if user is None:
            LoginFailure.objects.filter(created_at__lt=timezone.now() - WINDOW).delete()
            LoginFailure.objects.bulk_create([LoginFailure(key=key) for key in limits])
        else:
            LoginFailure.objects.filter(key=here).delete()
    return user


def _key(username):
    return f"u:{username}"[:120]


def clear_failures(user):
    """After a new PIN or password the person can log in at once."""
    key = _key(user.username)
    LoginFailure.objects.filter(Q(key=key) | Q(key__startswith=f"{key}|")).delete()


def home_url(user):
    return {User.Role.SUPERADMIN: "/manage/", User.Role.STUDENT: "/learn/"}.get(user.role, "/school/")
