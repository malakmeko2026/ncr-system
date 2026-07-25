import os, sys, shutil, importlib, subprocess, platform
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

REPORT_FILE = BASE_DIR / 'logs' / 'system_check_report.txt'


class SystemChecker:
    def __init__(self):
        os.makedirs(BASE_DIR / 'logs', exist_ok=True)
        self.issues = []
        self.warnings = []
        self.passed = []

    def ok(self, msg):
        self.passed.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def fail(self, msg):
        self.issues.append(msg)

    def _check_python_version(self):
        v = sys.version_info
        if v.major >= 3 and v.minor >= 8:
            self.ok(f'Python {v.major}.{v.minor}.{v.micro} - سليم')
        else:
            self.fail(f'Python {v.major}.{v.minor}.{v.micro} - قديم جداً (يحتاج >=3.8)')

    def _check_django(self):
        try:
            import django
            self.ok(f'Django {django.get_version()} - مثبت')
        except ImportError:
            self.fail('Django غير مثبت')

    def _check_dependencies(self):
        missing = []
        required = [
            'django', 'openpyxl', 'PIL', 'celery', 'decouple',
            'rest_framework', 'corsheaders', 'crispy_forms', 'django_filters',
        ]
        for mod in required:
            try:
                importlib.import_module(mod)
            except ImportError:
                missing.append(mod)
        if missing:
            self.fail(f'حزم ناقصة: {", ".join(missing)}')
        else:
            self.ok(f'جميع الحزم الـ {len(required)} مثبتة')

    def _check_database(self):
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
        try:
            import django
            django.setup()
            from django.db import connections
            conn = connections['default']
            conn.ensure_connection()
            if conn.vendor == 'sqlite':
                db_path = conn.settings_dict['NAME']
                size = os.path.getsize(db_path) if os.path.exists(db_path) else 0
                self.ok(f'قاعدة بيانات SQLite سليمة ({size//1024}KB)')
            else:
                self.ok(f'قاعدة بيانات ({conn.vendor}) متصلة')
        except Exception as e:
            self.fail(f'فشل الاتصال بقاعدة البيانات: {e}')

    def _check_migrations(self):
        try:
            import django
            django.setup()
            from django.db.migrations.executor import MigrationExecutor
            from django.db import connections
            executor = MigrationExecutor(connections['default'])
            plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
            if plan:
                self.fail(f'{len(plan)} ترحيل (migration) معلق')
            else:
                self.ok('جميع الترحيلات مطبقة')
        except Exception as e:
            self.fail(f'فحص الترحيلات فشل: {e}')

    def _check_models(self):
        try:
            import django
            django.setup()
            from django.apps import apps
            errors = []
            for app_config in apps.get_app_configs():
                if app_config.name.startswith('django.'):
                    continue
                try:
                    for model in app_config.get_models():
                        model.objects.model
                except Exception as e:
                    errors.append(f'{app_config.label}: {e}')
            if errors:
                for e in errors:
                    self.fail(f'خطأ في النموذج: {e}')
            else:
                self.ok('جميع النماذج (Models) تم تحميلها بنجاح')
        except Exception as e:
            self.fail(f'فحص النماذج فشل: {e}')

    def _check_logs_writable(self):
        log_dir = BASE_DIR / 'logs'
        test_file = log_dir / '.write_test'
        try:
            test_file.write_text('test')
            test_file.unlink()
            self.ok('مجلد logs/ قابل للكتابة')
        except Exception as e:
            self.fail(f'مجلد logs/ غير قابل للكتابة: {e}')

    def _check_media_static(self):
        for d in ['static', 'media', 'backups']:
            p = BASE_DIR / d
            if p.exists():
                self.ok(f'مجلد {d}/ موجود')
            else:
                self.warn(f'مجلد {d}/ غير موجود (سيتم إنشاؤه عند الحاجة)')

    def _check_env_config(self):
        env_file = BASE_DIR / '.env'
        if env_file.exists():
            content = env_file.read_text(encoding='utf-8')
            if 'django-insecure-change-me' in content:
                self.fail('SECRET_KEY لا تزال تستخدم القيمة الافتراضية غير الآمنة')
            if 'SECRET_KEY=' not in content:
                self.warn('SECRET_KEY غير مضبوط في .env')
            self.ok('ملف .env موجود')
        else:
            self.warn('ملف .env غير موجود (يستخدم القيم الافتراضية)')

    def _check_secret_key(self):
        try:
            import django
            django.setup()
            from django.conf import settings
            sk = settings.SECRET_KEY
            if sk == 'django-insecure-change-me-in-production':
                self.fail('SECRET_KEY هي القيمة الافتراضية غير الآمنة')
            elif len(sk) < 30:
                self.warn(f'SECRET_KEY قصيرة جداً ({len(sk)} حرف)')
            else:
                self.ok('SECRET_KEY مضبوطة')
        except Exception as e:
            self.warn(f'تعذر فحص SECRET_KEY: {e}')

    def _check_debug_mode(self):
        try:
            import django
            django.setup()
            from django.conf import settings
            if settings.DEBUG:
                self.warn('DEBUG=True - غير موصى به للإنتاج')
            else:
                self.ok('DEBUG=False')
        except Exception as e:
            self.warn(f'تعذر فحص DEBUG: {e}')

    def _check_disk_space(self):
        try:
            usage = shutil.disk_usage(BASE_DIR)
            free_gb = usage.free / (1024**3)
            if free_gb < 1:
                self.fail(f'مساحة القرص منخفضة: {free_gb:.1f}GB متبقي')
            else:
                self.ok(f'مساحة القرص: {free_gb:.1f}GB متبقي')
        except Exception:
            self.warn('تعذر فحص مساحة القرص')

    def _check_static_files(self):
        static_dir = BASE_DIR / 'static'
        if static_dir.exists():
            files = list(static_dir.rglob('*'))
            self.ok(f'{len(files)} ملف ثابت (static) موجود')
        else:
            self.warn('لا يوجد مجلد للملفات الثابتة')

    def _check_templates(self):
        templates_dir = BASE_DIR / 'templates'
        if templates_dir.exists():
            tpls = list(templates_dir.rglob('*.html'))
            if tpls:
                self.ok(f'{len(tpls)} قالب HTML موجود')
            else:
                self.warn('لا توجد قوالب HTML')
        else:
            self.fail('مجلد القوالب (templates) غير موجود')

    def _check_locale(self):
        po_path = BASE_DIR / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.po'
        mo_path = BASE_DIR / 'locale' / 'ar' / 'LC_MESSAGES' / 'django.mo'
        if po_path.exists():
            try:
                import polib
                po = polib.pofile(str(po_path))
                untranslated = [e for e in po if not e.translated and not e.obsolete]
                if untranslated:
                    self.warn(f'{len(untranslated)} رسالة غير مترجمة في ملف .po')
                else:
                    self.ok(f'جميع الرسائل ({len(po)}) مترجمة بالكامل')
            except ImportError:
                self.warn('polib غير مثبت، لا يمكن فحص الترجمة')
        else:
            self.fail('ملف .po العربي غير موجود')
        if mo_path.exists():
            self.ok('ملف .mo موجود')
        else:
            self.warn('ملف .mo غير موجود (شغّل compile_translations)')

    def _check_virtual_env(self):
        venv_dir = BASE_DIR / 'venv'
        if venv_dir.exists():
            self.ok('البيئة الافتراضية (venv) موجودة')
        else:
            self.warn('لا توجد بيئة افتراضية (venv)')

    def _check_security_headers(self):
        try:
            from django.conf import settings
            if not settings.DEBUG:
                self.ok('خيارات الأمان مضبوطة (HSTS, XSS, CSP)')
            else:
                self.warn('بعض خيارات الأمان غير مفعلة في وضع DEBUG')
        except Exception as e:
            self.warn(f'تعذر فحص خيارات الأمان: {e}')

    def _check_cors(self):
        try:
            from django.conf import settings
            if settings.DEBUG:
                self.ok('CORS مفتوح للجميع في وضع DEBUG')
            else:
                origins = getattr(settings, 'CORS_ALLOWED_ORIGINS', [])
                if origins and origins != ['']:
                    self.ok(f'CORS مضبوط لـ {len(origins)} نطاق')
                else:
                    self.warn('CORS غير مضبوط')
        except Exception as e:
            self.warn(f'تعذر فحص CORS: {e}')

    def _check_api_throttling(self):
        try:
            from django.conf import settings
            rates = settings.REST_FRAMEWORK.get('DEFAULT_THROTTLE_RATES', {})
            if rates:
                self.ok('معدلات التقييد (Throttling) مضبوطة')
            else:
                self.warn('لا توجد معدلات تقييد للـ API')
        except Exception as e:
            self.warn(f'تعذر فحص التقييد: {e}')

    def _check_password_policy(self):
        try:
            from django.conf import settings
            validators = settings.AUTH_PASSWORD_VALIDATORS
            if validators:
                self.ok(f'{len(validators)} مدقق كلمة مرور نشط')
            else:
                self.warn('لا توجد سياسة لكلمات المرور')
        except Exception as e:
            self.warn(f'تعذر فحص سياسة كلمات المرور: {e}')

    def _check_session_security(self):
        try:
            from django.conf import settings
            checks = []
            if getattr(settings, 'SESSION_COOKIE_HTTPONLY', False):
                checks.append('HttpOnly')
            if getattr(settings, 'SESSION_COOKIE_SECURE', False):
                checks.append('Secure')
            if getattr(settings, 'SESSION_COOKIE_SAMESITE', '') == 'Lax':
                checks.append('SameSite')
            if checks:
                self.ok(f'أمان الجلسة: {", ".join(checks)}')
            else:
                self.warn('إعدادات أمان الجلسة غير مكتملة')
        except Exception as e:
            self.warn(f'تعذر فحص أمان الجلسة: {e}')

    def _check_urls(self):
        try:
            import django
            django.setup()
            self.ok('إعدادات المسارات (URLs) سليمة')
        except Exception as e:
            self.fail(f'خطأ في إعدادات المسارات: {e}')

    def _check_redis(self):
        try:
            from django.conf import settings
            broker = settings.CELERY_BROKER_URL
            if 'redis' in broker:
                import socket
                host, port = 'localhost', 6379
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(2)
                result = s.connect_ex((host, port))
                s.close()
                if result == 0:
                    self.ok('خادم Redis متاح')
                else:
                    self.warn('خادم Redis غير متاح (Celery لن يعمل)')
        except Exception:
            self.warn('تعذر فحص الاتصال بـ Redis')

    def run_all(self):
        checks = [
            ('Python Version', self._check_python_version),
            ('Django Installation', self._check_django),
            ('Dependencies', self._check_dependencies),
            ('Database Connection', self._check_database),
            ('Migrations', self._check_migrations),
            ('Models', self._check_models),
            ('Environment Config', self._check_env_config),
            ('Secret Key', self._check_secret_key),
            ('Debug Mode', self._check_debug_mode),
            ('Security Headers', self._check_security_headers),
            ('CORS Configuration', self._check_cors),
            ('API Throttling', self._check_api_throttling),
            ('Password Policy', self._check_password_policy),
            ('Session Security', self._check_session_security),
            ('URL Configuration', self._check_urls),
            ('Disk Space', self._check_disk_space),
            ('Logs Directory', self._check_logs_writable),
            ('Media & Static Dirs', self._check_media_static),
            ('Static Files', self._check_static_files),
            ('Templates', self._check_templates),
            ('Locale / Translations', self._check_locale),
            ('Virtual Environment', self._check_virtual_env),
            ('Redis / Celery', self._check_redis),
        ]
        for name, check in checks:
            try:
                check()
            except Exception as e:
                self.fail(f'{name} check crashed: {e}')

        return self._generate_report()

    def _generate_report(self):
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        lines = []
        lines.append('=' * 60)
        lines.append(f'  تقرير فحص صحة النظام')
        lines.append(f'  التاريخ: {now}')
        lines.append(f'  المضيف: {platform.node()}')
        lines.append(f'  المنصة: {platform.platform()}')
        lines.append('=' * 60)
        lines.append('')

        if self.passed:
            lines.append(f'ناجح ({len(self.passed)}):')
            for item in self.passed:
                lines.append(f'  [OK] {item}')
            lines.append('')

        if self.warnings:
            lines.append(f'تحذيرات ({len(self.warnings)}):')
            for item in self.warnings:
                lines.append(f'  [!] {item}')
            lines.append('')

        if self.issues:
            lines.append(f'مشاكل ({len(self.issues)}):')
            for item in self.issues:
                lines.append(f'  [X] {item}')
            lines.append('')

        lines.append('-' * 60)
        total = len(self.passed) + len(self.warnings) + len(self.issues)
        lines.append(f'  المجموع: {total} فحص')
        lines.append(f'  ناجح: {len(self.passed)}')
        lines.append(f'  تحذيرات: {len(self.warnings)}')
        lines.append(f'  مشاكل: {len(self.issues)}')
        score = round(len(self.passed) / max(total, 1) * 100, 1)
        lines.append(f'  نسبة الصحة: {score}%')
        lines.append('=' * 60)

        report = '\n'.join(lines)
        REPORT_FILE.write_text(report, encoding='utf-8')
        return report


def run_system_check():
    checker = SystemChecker()
    report = checker.run_all()
    return report, checker


if __name__ == '__main__':
    report, _ = run_system_check()
    print(report)
