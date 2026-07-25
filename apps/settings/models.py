from django.db import models
from django.utils.translation import gettext_lazy as _


class SystemSetting(models.Model):

    CATEGORY_CHOICES = [
        ('general', _('General')),
        ('appearance', _('Appearance')),
        ('audit', _('Audit Log')),
        ('performance', _('Performance')),
        ('security', _('Security')),
    ]

    CATEGORY_ICONS = {
        'general': 'bi-gear',
        'appearance': 'bi-palette',
        'audit': 'bi-journal-text',
        'performance': 'bi-speedometer2',
        'security': 'bi-shield-check',
    }

    key = models.CharField(max_length=100, unique=True, verbose_name=_('Key'))
    value = models.TextField(blank=True, verbose_name=_('Value'))
    description = models.CharField(max_length=255, blank=True, verbose_name=_('Description'))
    is_public = models.BooleanField(default=False, help_text=_('Visible in settings UI'))
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='general', verbose_name=_('Category'))
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'key']
        verbose_name = _('System Setting')
        verbose_name_plural = _('System Settings')

    def __str__(self):
        return self.key

    def icon(self):
        return self.CATEGORY_ICONS.get(self.category, 'bi-gear')

    @classmethod
    def get(cls, key, default=''):
        try:
            return cls.objects.get(key=key).value
        except cls.DoesNotExist:
            return default

    @classmethod
    def set(cls, key, value, description='', is_public=False, category='general'):
        obj, _ = cls.objects.update_or_create(
            key=key,
            defaults={'value': value, 'description': description, 'is_public': is_public, 'category': category}
        )
        return obj

    @classmethod
    def get_categorized(cls):
        from collections import OrderedDict
        grouped = OrderedDict()
        for code, label in cls.CATEGORY_CHOICES:
            grouped[code] = {'label': label, 'icon': cls.CATEGORY_ICONS.get(code, 'bi-gear'), 'settings': []}
        for s in cls.objects.filter(is_public=True).order_by('category', 'key'):
            cat = s.category if s.category in grouped else 'general'
            grouped[cat]['settings'].append(s)
        return grouped
