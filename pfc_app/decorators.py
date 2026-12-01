from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def somente_admin(view):
    @wraps(view)
    @login_required
    def protegida(request, *args, **kwargs):
        if not request.user.is_active or request.user.role != "ADMIN":
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return protegida
