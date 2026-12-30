import os
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateStorage(FileSystemStorage):
    """Files with no public URL. Views must check permission, then stream them."""

    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(settings.PRIVATE_MEDIA_ROOT)

    def url(self, name):
        raise ValueError("Private files have no public URL.")


def private_storage():
    if getattr(settings, "PRIVATE_FILES_IN_DATABASE", False):
        from .dbstorage import DatabaseStorage

        return DatabaseStorage()
    return PrivateStorage()


def upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".pdf", ".jpg", ".png", ".webp"):
        ext = ""  # never keep a name a browser could run, such as .html
    return f"{instance._meta.model_name}/{uuid.uuid4().hex}{ext}"
