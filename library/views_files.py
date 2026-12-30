import base64
import os
import re

from django.contrib.staticfiles import finders
from django.http import FileResponse, Http404, HttpResponse
from django.urls import reverse
from django.shortcuts import get_object_or_404, render
from django.utils.text import get_valid_filename

from accounts.decorators import role_required
from learning.services import record

from .access import visible_books, visible_items
from .models import LessonPdf


PICTURES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def stream(field, content_type=None, **kwargs):
    """Send a private file. Callers must have checked permission already."""
    try:
        handle = field.open("rb")
    except (FileNotFoundError, ValueError) as exc:
        raise Http404 from exc
    if content_type is None:
        content_type = PICTURES.get(os.path.splitext(field.name)[1].lower())
        if content_type is None:  # not a picture: never let the browser open it on our address
            content_type, kwargs["as_attachment"] = "application/octet-stream", True
    response = FileResponse(handle, content_type=content_type, **kwargs)
    response["Cache-Control"] = "private, no-cache"
    if content_type != "application/pdf":
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


@role_required()
def pdf_view(request, pk):
    pdf = get_object_or_404(visible_items(request.user, LessonPdf), pk=pk)
    download = request.GET.get("download") == "1"
    if download and not pdf.can_download:
        raise Http404
    return stream(pdf.file, "application/pdf", as_attachment=download, filename=get_valid_filename(pdf.title[:80] + ".pdf"))


@role_required()
def pdf_reader(request, pk):
    pdf = get_object_or_404(visible_items(request.user, LessonPdf).select_related("lesson"), pk=pk)
    if request.user.role == "student":
        record(request.user, pdf.lesson, pdf_opened=True)
    return render(request, "reader.html", {"pdf": pdf, "pdfjs_base": reverse("pdfjs_asset", args=["x"])[:-1]})


@role_required()
def cover_view(request, pk):
    return stream(get_object_or_404(visible_books(request.user).exclude(cover=""), pk=pk).cover)


ASSET_TYPES = {".wasm": "application/wasm", ".js": "text/javascript", ".mjs": "text/javascript", ".ttf": "font/ttf", ".icc": "application/vnd.iccprofile"}


def pdfjs_asset(request, name):
    """The PDF viewer's extra files (decoders, fonts). CodeAIBC stores project files as text,
    so there the binary ones are uploaded as "<name>.b64" and decoded here."""
    if not re.fullmatch(r"[\w-]+(?:/[\w.-]+)*", name) or ".." in name:
        raise Http404
    path = finders.find(f"vendor/pdfjs/{name}")
    if path:
        with open(path, "rb") as f:
            data = f.read()
    elif path := finders.find(f"vendor/pdfjs/{name}.b64"):
        with open(path, "rb") as f:
            data = base64.b64decode(f.read())
    else:
        raise Http404
    response = HttpResponse(data, content_type=ASSET_TYPES.get(os.path.splitext(name)[1], "application/octet-stream"))
    response["Cache-Control"] = "public, max-age=86400"
    return response
