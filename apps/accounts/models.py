from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import get_language, gettext_lazy as _


class Role(models.Model):
    code = models.CharField(max_length=30, primary_key=True, verbose_name=_('Code'))
    name = models.CharField(max_length=100, verbose_name=_('Name'))
    name_ar = models.CharField(max_length=100, blank=True, verbose_name=_('Arabic Name'))
    is_active = models.BooleanField(default=True, verbose_name=_('Active'))
    order = models.IntegerField(default=0, verbose_name=_('Order'))

    class Meta:
        ordering = ['order', 'code']
        verbose_name = _('Role')
        verbose_name_plural = _('Roles')

    def display_name(self):
        if get_language() == 'ar' and self.name_ar:
            return self.name_ar
        return self.name

    def __str__(self):
        return self.display_name()


class User(AbstractUser):
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, null=True, blank=True,
        verbose_name=_('Role')
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)
    can_approve_quality = models.BooleanField(default=False, verbose_name=_('Can Approve (Quality Manager)'))
    can_approve_project = models.BooleanField(default=False, verbose_name=_('Can Approve (Project Manager)'))
    can_approve_direct = models.BooleanField(default=False, verbose_name=_('Can Approve (Direct Manager)'))
    can_edit_quality_details = models.BooleanField(default=False, verbose_name=_('Can Edit Quality Details'))

    class Meta:
        verbose_name = _('User')
        verbose_name_plural = _('Users')

    def __str__(self):
        return f"{self.get_full_name() or self.username} - {self.role.display_name() if self.role else '-'}"


class UserPermissionOverride(models.Model):
    CATEGORY_CHOICES = [
        ('MODULE', _('Module')),
        ('WIDGET', _('Widget')),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='permission_overrides')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, verbose_name=_('Category'))
    key = models.CharField(max_length=50, verbose_name=_('Key'))
    value = models.BooleanField(default=True, verbose_name=_('Value'))

    class Meta:
        unique_together = ('user', 'category', 'key')
        verbose_name = _('User Permission Override')
        verbose_name_plural = _('User Permission Overrides')

    def __str__(self):
        return f"{self.user.username} - {self.category}:{self.key}={self.value}"
