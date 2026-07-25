from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from services.security import login_rate_limit, rotate_csrf_on_login, SecurityAudit
from .forms import LoginForm

@login_rate_limit
@rotate_csrf_on_login
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:home')
    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            login(request, form.get_user())
            return redirect('dashboard:home')
        else:
            username = request.POST.get('username', 'unknown')
            SecurityAudit.log_failed_login(username, request)
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('accounts:login')


@login_required
def profile_view(request):
    password_form = PasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == 'POST' and 'change_password' in request.POST:
        if password_form.is_valid():
            user = password_form.save()
            update_session_auth_hash(request, user)
            messages.success(request, _('Password changed successfully.'))
            return redirect('accounts:profile')
    return render(request, 'accounts/profile.html', {
        'password_form': password_form,
    })
