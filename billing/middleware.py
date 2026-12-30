from django.shortcuts import redirect, render

from .services import access_state

ALWAYS = ("/login/", "/logout/", "/password/", "/static/", "/school/billing/", "/files/receipt/", "/pdfjs/")


class PlanMiddleware:
    """Stops a school whose plan has ended. The school admin can still reach billing."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if request.path_info != "/" and user.is_authenticated and user.school_id:
            request.plan_state = access_state(user.school)
            if request.plan_state == "expired" and not request.path_info.startswith(ALWAYS):
                if user.role == "school_admin":
                    return redirect("school_billing")
                return render(request, "school/blocked.html", status=403)
        return self.get_response(request)
