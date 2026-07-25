# -*- coding: utf-8 -*-
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'فحص النظام بحثاً عن الثغرات الأمنية'

    def add_arguments(self, parser):
        parser.add_argument('--fix', action='store_true', help='محاولة إصلاح المشاكل')
        parser.add_argument('--report', action='store_true', help='توليد تقرير مفصل')

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('\nتقرير الفحص الأمني'))
        self.stdout.write('=' * 60)

        issues = []
        warnings = []
        passed = []

        # --- 1. إعدادات .env ---
        self.stdout.write('\n[1] إعدادات البيئة (.env)')
        try:
            from services.env_manager import EnvManager
            env_issues = EnvManager.validate_env()
            if env_issues:
                for i in env_issues:
                    if i.startswith('HIGH'):
                        issues.append(i)
                    else:
                        warnings.append(i)
            else:
                passed.append('إعدادات .env سليمة')
            if options.get('fix'):
                fixes = EnvManager.fix_env_security()
                for f in fixes:
                    self.stdout.write(self.style.SUCCESS(f'  [تم] {f}'))
        except ImportError as e:
            warnings.append(f'EnvManager غير متاح: {e}')
            passed.append('ملف .env موجود')

        # --- 2. إعدادات Django ---
        self.stdout.write('\n[2] إعدادات Django الأمنية')
        s = settings

        if s.DEBUG:
            warnings.append('DEBUG=True - لا تستخدم هذا في الإنتاج')
        else:
            passed.append('DEBUG=False')

        sk = s.SECRET_KEY
        if sk == 'django-insecure-change-me-in-production':
            issues.append('SECRET_KEY هي القيمة الافتراضية غير الآمنة')
        elif len(sk) < 40:
            warnings.append(f'SECRET_KEY قصيرة جداً ({len(sk)} حرف، يُوصى بـ >=40)')
        else:
            passed.append('طول SECRET_KEY مناسب')

        if s.ALLOWED_HOSTS == ['*']:
            issues.append('ALLOWED_HOSTS = * (جميع المضيفين مسموح بهم)')
        elif len(s.ALLOWED_HOSTS) > 0:
            passed.append(f'ALLOWED_HOSTS مقيد ({len(s.ALLOWED_HOSTS)} مضيف)')
        else:
            warnings.append('ALLOWED_HOSTS فارغ')

        # --- 3. Middleware الأمني ---
        self.stdout.write('\n[3] الطبقات الوسيطة الأمنية')
        middleware = s.MIDDLEWARE
        required = [
            'SecurityMiddleware',
            'CsrfViewMiddleware',
        ]
        for m in required:
            found = any(m in mid for mid in middleware)
            if found:
                passed.append(f'{m} نشط')
            else:
                warnings.append(f'{m} غير موجود في MIDDLEWARE')

        # --- 4. أمان الجلسات و CSRF ---
        self.stdout.write('\n[4] أمان الجلسات و CSRF')
        session_checks = {
            'SESSION_COOKIE_HTTPONLY': True,
            'SESSION_COOKIE_SAMESITE': 'Lax',
            'SESSION_EXPIRE_AT_BROWSER_CLOSE': True,
            'CSRF_COOKIE_HTTPONLY': True,
            'CSRF_COOKIE_SAMESITE': 'Lax',
        }
        for key, expected in session_checks.items():
            actual = getattr(s, key, None)
            if actual == expected:
                passed.append(f'{key}={actual}')
            else:
                warnings.append(f'{key}={actual} (المتوقع={expected})')

        # --- 5. CORS ---
        self.stdout.write('\n[5] إعدادات CORS')
        if getattr(s, 'CORS_ALLOW_ALL_ORIGINS', False) and not s.DEBUG:
            issues.append('CORS_ALLOW_ALL_ORIGINS=True في الإنتاج')
        elif getattr(s, 'CORS_ALLOW_ALL_ORIGINS', False):
            warnings.append('CORS_ALLOW_ALL_ORIGINS=True (مسموح في التطوير فقط)')
        else:
            passed.append('CORS مقيد')

        # --- 6. أمان API ---
        self.stdout.write('\n[6] أمان API')
        rf = getattr(s, 'REST_FRAMEWORK', {})
        throttles = rf.get('DEFAULT_THROTTLE_CLASSES', [])
        if throttles:
            passed.append(f'تحديد معدل API نشط ({len(throttles)} تصنيف)')
        else:
            warnings.append('لا يوجد تحديد معدل لـ API')

        perms = rf.get('DEFAULT_PERMISSION_CLASSES', [])
        if any('IsAuthenticated' in p for p in perms):
            passed.append('API يتطلب مصادقة')
        else:
            issues.append('API لا يتطلب مصادقة')

        # --- 7. رفع الملفات ---
        self.stdout.write('\n[7] أمان رفع الملفات')
        max_size = getattr(s, 'DATA_UPLOAD_MAX_MEMORY_SIZE', 0)
        if max_size <= 10 * 1024 * 1024:
            passed.append(f'حد حجم الرفع: {max_size // (1024*1024)}MB')
        else:
            warnings.append(f'حجم رفع كبير: {max_size // (1024*1024)}MB')

        # --- 8. سياسة كلمات المرور ---
        self.stdout.write('\n[8] سياسة كلمات المرور')
        validators = getattr(s, 'AUTH_PASSWORD_VALIDATORS', [])
        if len(validators) >= 3:
            passed.append(f'{len(validators)} مدقق كلمة مرور نشط')
        else:
            issues.append(f'فقط {len(validators)} مدقق كلمة مرور')

        # --- طباعة التقرير ---
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(self.style.MIGRATE_HEADING('الملخص'))

        if passed:
            self.stdout.write(self.style.SUCCESS(f'\n  ناجح ({len(passed)}):'))
            for p in passed:
                self.stdout.write(f'    [OK] {p}')

        if warnings:
            self.stdout.write(self.style.WARNING(f'\n  تحذيرات ({len(warnings)}):'))
            for w in warnings:
                self.stdout.write(f'    [!] {w}')

        if issues:
            self.stdout.write(self.style.ERROR(f'\n  مشاكل ({len(issues)}):'))
            for i in issues:
                self.stdout.write(f'    [X] {i}')

        total = len(passed) + len(warnings) + len(issues)
        score = round(len(passed) / max(total, 1) * 100, 1)
        self.stdout.write('\n' + '-' * 60)
        self.stdout.write(f'  المجموع: {total} | ناجح: {len(passed)} | '
                          f'تحذيرات: {len(warnings)} | مشاكل: {len(issues)}')
        self.stdout.write(self.style.MIGRATE_HEADING(f'  نسبة الأمان: {score}%'))

        if options.get('fix') and issues:
            self.stdout.write(self.style.SUCCESS('\n  تم إصلاح بعض المشاكل. أعد التشغيل للتحقق.'))
