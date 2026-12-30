"""A form sent twice (double tap, refresh, slow internet) is saved once."""
import uuid
from datetime import timedelta

from django.utils import timezone

from .models import UsedToken


def first_time(request):
    """False when this very form was already saved. Call it inside the transaction that saves."""
    try:
        token = uuid.UUID(request.POST.get("form_token", ""))
    except ValueError:
        return True
    UsedToken.objects.filter(created_at__lt=timezone.now() - timedelta(days=2)).delete()
    return UsedToken.objects.get_or_create(token=token)[1]
