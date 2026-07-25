from django.core.management.base import BaseCommand
from apps.settings.models import SystemSetting


class Command(BaseCommand):
    help = 'Toggle or check maintenance mode status'

    def add_arguments(self, parser):
        parser.add_argument('--on', action='store_true', help='Enable maintenance mode')
        parser.add_argument('--off', action='store_true', help='Disable maintenance mode')
        parser.add_argument('--status', action='store_true', help='Check current status')

    def handle(self, *args, **options):
        current = SystemSetting.get('maintenance_mode', '0').strip()
        if current not in ('0', '1'):
            current = '0'

        if options.get('status'):
            self.stdout.write(f'Maintenance mode is {"ON" if current == "1" else "OFF"}')
            return

        if options.get('on'):
            SystemSetting.set('maintenance_mode', '1', 'Maintenance mode enabled via command', True, 'general')
            self.stdout.write(self.style.SUCCESS('Maintenance mode ENABLED'))
        elif options.get('off'):
            SystemSetting.set('maintenance_mode', '0', 'Maintenance mode disabled via command', True, 'general')
            self.stdout.write(self.style.SUCCESS('Maintenance mode DISABLED'))
        else:
            self.stdout.write(f'Maintenance mode is {"ON" if current == "1" else "OFF"}')
            self.stdout.write('Use --on or --off to change')
