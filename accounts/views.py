from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .auth import TooManyTries, home_url, login_user


def login_view(request):
    if request.user.is_authenticated:
        return redirect(home_url(request.user))
    ctx = {"next": request.POST.get("next") or request.GET.get("next", "")}
    if request.method == "POST":
        ctx |= {"identifier": request.POST.get("identifier", ""), "school_code": request.POST.get("school_code", "")}
        try:
            user = login_user(request, ctx["identifier"], request.POST.get("secret", ""), ctx["school_code"])
        except TooManyTries:
            ctx["error"] = "Too many tries. Please wait 15 minutes and try again."
        else:
            if user and user.school and user.school.is_closed:
                ctx["error"] = "This school's account is paused. Please contact ReadfordEdu."
            elif user:
                login(request, user)
                safe = url_has_allowed_host_and_scheme(ctx["next"], {request.get_host()}, request.is_secure())
                return redirect(ctx["next"] if ctx["next"] and safe else home_url(user))
            else:
                ctx["error"] = "Login details are not correct."
    return render(request, "public/login.html", ctx)


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def password_view(request):
    if request.user.role == "student":
        raise PermissionDenied  # the school issues student PINs
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        user.must_change_password = False
        user.save(update_fields=["must_change_password"])
        update_session_auth_hash(request, user)
        messages.success(request, "Your password has been changed.")
        return redirect(home_url(user))
    return render(request, "public/password.html", {"form": form})
