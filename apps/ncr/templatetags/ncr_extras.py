from django import template
from django.utils.html import format_html
from django.utils.translation import gettext as _

register = template.Library()


@register.simple_tag
def url_replace(request, field, value):
    d = request.GET.copy()
    d[field] = value
    return d.urlencode()


@register.simple_tag
def sortable_th(field, label, request):
    sort_by = request.GET.get('sort', '')
    sort_dir = request.GET.get('dir', '')
    is_active = sort_by == field
    next_dir = 'desc' if (is_active and sort_dir == 'asc') else 'asc'
    icon = ''
    if is_active:
        icon = ' \u25b2' if sort_dir == 'asc' else ' \u25bc'
    qs = request.GET.copy()
    qs['sort'] = field
    qs['dir'] = next_dir
    if 'tab' not in qs:
        qs['tab'] = 'ncrs'
    return format_html(
        '<a href="?{}" class="text-decoration-none text-dark">{}{}</a>', qs.urlencode(), label, icon
    )


@register.filter
def perm_name(permission):
    return _(permission.name)


@register.filter
def in_roles(role_code, assigned_roles_str):
    if not assigned_roles_str:
        return False
    return role_code in [r.strip() for r in assigned_roles_str.split(',')]


@register.filter
def dict_key(d, key):
    if d is None:
        return None
    return d.get(key, {})


@register.filter
def mul(value, arg):
    try:
        return int(value) * int(arg)
    except (ValueError, TypeError):
        return 0

