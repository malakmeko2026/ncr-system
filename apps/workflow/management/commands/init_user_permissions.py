from django.core.management.base import BaseCommand
from django.contrib.auth.models import Permission
from apps.accounts.models import Role, User


class Command(BaseCommand):
    help = 'Assign default Django permissions to all users based on their role'

    ADD_ROLES = {'ADMIN', 'MANAGER'}
    CHANGE_ROLES = {'ADMIN', 'MANAGER'}

    def handle(self, *args, **options):
        view_ncr = Permission.objects.get(codename='view_ncr')
        add_ncr = Permission.objects.get(codename='add_ncr')
        change_ncr = Permission.objects.get(codename='change_ncr')

        updated = 0
        for u in User.objects.all():
            changed = False
            if not u.user_permissions.filter(id=view_ncr.id).exists():
                u.user_permissions.add(view_ncr)
                changed = True
            if u.role and u.role.code in self.ADD_ROLES and not u.user_permissions.filter(id=add_ncr.id).exists():
                u.user_permissions.add(add_ncr)
                changed = True
            if u.role and u.role.code in self.CHANGE_ROLES and not u.user_permissions.filter(id=change_ncr.id).exists():
                u.user_permissions.add(change_ncr)
                changed = True
            if changed:
                updated += 1
                self.stdout.write(f'  {u.username} ({u.role.code if u.role else "-"}): updated')
        self.stdout.write(self.style.SUCCESS(f'Updated {updated} user(s)'))
