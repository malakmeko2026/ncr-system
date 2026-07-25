from django.shortcuts import render, redirect
from apps.workflow.models import ModulePermission
from apps.accounts.models import UserPermissionOverride


def _get_module_access(user, module_code):
    """Check module access considering user-level overrides."""
    override = UserPermissionOverride.objects.filter(
        user=user, category='MODULE', key=module_code
    ).first()
    if override is not None:
        return override.value
    return ModulePermission.objects.filter(
        role=user.role, module=module_code, can_access=True
    ).exists()


def module_access_required(module_code):
    def decorator(view_func):
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if request.user.is_staff:
                return view_func(request, *args, **kwargs)
            if not _get_module_access(request.user, module_code):
                return render(request, 'access_denied.html', status=403)
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator
