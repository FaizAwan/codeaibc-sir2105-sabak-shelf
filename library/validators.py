import os

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image


def validate_pdf(file):
    if file.size > settings.PDF_MAX_BYTES:
        raise ValidationError(f"This PDF is too big. The maximum is {settings.PDF_MAX_BYTES // (1024 * 1024)} MB.")
    file.seek(0)
    head = file.read(5)
    file.seek(0)
    if head != b"%PDF-":
        raise ValidationError("This file is not a PDF.")


def validate_image(file):
    if file.size > settings.IMAGE_MAX_BYTES:
        raise ValidationError("This picture is too big. The maximum is 5 MB.")
    try:
        file.seek(0)
        with Image.open(file, formats=["JPEG", "PNG", "WEBP"]) as img:
            kind = img.format
            img.verify()
    except Exception as exc:
        raise ValidationError("Please upload a JPG, PNG or WebP picture.") from exc
    finally:
        file.seek(0)
    # Trust what the file is, not what it is called.
    file.name = os.path.splitext(file.name)[0] + {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[kind]
