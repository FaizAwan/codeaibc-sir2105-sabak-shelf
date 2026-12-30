import re

from django.conf import settings
from django.http import HttpResponseBadRequest
from django.middleware.csrf import CsrfViewMiddleware


class RefuseNulMiddleware:
    """PostgreSQL cannot store a NUL character, and no real person types one."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        for data in (request.GET, request.POST):
            if any("\0" in value for values in data.lists() for value in values[1]):
                return HttpResponseBadRequest("This text has a character that cannot be saved.")
        return self.get_response(request)


class SandboxCsrfMiddleware(CsrfViewMiddleware):
    """CodeAIBC Studio shows apps in a browser sandbox, where the browser sends no Origin or
    Referer header. Django then refused every form ("Referer checking failed"). Only that
    missing-header case is skipped: the secret token is still required, and a wrong Referer
    is still refused."""

    def _check_referer(self, request):
        if request.META.get("HTTP_REFERER") is None:
            return
        super()._check_referer(request)


class PrefixLinksMiddleware:
    """Under a sub-folder (FORCE_SCRIPT_NAME, e.g. /sir2105/sabak-shelf) adds it to links written as "/page/"."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        prefix = (settings.FORCE_SCRIPT_NAME or "").rstrip("/")
        if prefix and not response.streaming and "text/html" in response.get("Content-Type", ""):
            pattern = re.compile(r'(\s(?:href|action|src|formaction|data-[\w-]+)=["\'])/(?!/)(?!' + re.escape(prefix[1:]) + r'(?:/|["\']))')
            response.content = pattern.sub(lambda m: m[1] + prefix + "/", response.content.decode(response.charset)).encode(response.charset)
        return response
