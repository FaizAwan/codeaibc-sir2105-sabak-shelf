from functools import wraps

from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.school and request.user.school.is_closed:
                logout(request)
                return redirect("login")
            if request.user.must_change_password:
                return redirect("password")
            if roles and request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


superadmin_only = role_required("superadmin")
school_admin_only = role_required("school_admin")
school_staff = role_required("school_admin", "teacher")
student_only = role_required("student")
