import sys, os, traceback, logging, json, smtplib
from datetime import datetime
from functools import wraps
from pathlib import Path
from email.mime.text import MIMEText

BASE_DIR = Path(__file__).resolve().parent.parent

logger = logging.getLogger('ncr.error_handler')

ERROR_LOG = BASE_DIR / 'logs' / 'error_handler.log'


class AutoErrorHandler:
    def __init__(self):
        os.makedirs(BASE_DIR / 'logs', exist_ok=True)
        self._setup_logging()

    def _setup_logging(self):
        if not logger.handlers:
            handler = logging.FileHandler(ERROR_LOG, encoding='utf-8')
            handler.setFormatter(logging.Formatter(
                '%(asctime)s | %(levelname)s | %(message)s'
            ))
            logger.addHandler(handler)
            logger.setLevel(logging.ERROR)

    def _log_error(self, exc, context, func_name):
        tb = traceback.format_exc()
        logger.error(
            f'[CONTEXT: {context}] [FUNCTION: {func_name}]\n'
            f'ERROR: {exc}\nTRACE: {tb}'
        )

    def catch_and_log(self, context=''):
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    self._log_error(e, context, func.__name__)
                    raise
            return wrapper
        return decorator

    def safe_call(self, func, default=None, context='', *args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            self._log_error(e, context, getattr(func, '__name__', 'anonymous'))
            return default

    def handle_view_error(self, request=None):
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    context = request.path if request and hasattr(request, 'path') else 'unknown'
                    self._log_error(e, context, func.__name__)
                    from django.contrib import messages
                    from django.shortcuts import redirect
                    if request and hasattr(request, 'session'):
                        messages.error(request, f'خطأ في النظام: {e}')
                        referer = request.META.get('HTTP_REFERER', '/')
                        return redirect(referer)
                    raise
            return wrapper
        return decorator


handler = AutoErrorHandler()


def auto_retry(max_retries=3, delay=1, context=''):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            import time
            last_exc = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    logger.warning(
                        f'[RETRY {attempt}/{max_retries}] {func.__name__}: {e}'
                    )
                    if attempt < max_retries:
                        time.sleep(delay)
            logger.error(
                f'[RETRY FAILED after {max_retries}] {func.__name__}: {last_exc}'
            )
            raise last_exc
        return wrapper
    return decorator


class DataValidator:
    @staticmethod
    def safe_int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def safe_float(value, default=0.0):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def safe_str(value, default=''):
        try:
            return str(value).strip() if value is not None else default
        except Exception:
            return default

    @staticmethod
    def safe_date(value):
        if not value:
            return None
        from datetime import datetime
        if isinstance(value, datetime):
            return value.date() if hasattr(value, 'date') else value
        if isinstance(value, str):
            for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
                try:
                    return datetime.strptime(value.strip(), fmt).date()
                except ValueError:
                    continue
        return None

    @staticmethod
    def validate_row(row, expected_len, name='row'):
        if not row:
            return False
        clean = [c for c in row if c is not None]
        if len(clean) < expected_len:
            logger.warning(f'Validation failed for {name}: expected {expected_len} cols, got {len(clean)}')
            return False
        return True


class ErrorReportingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
            return response
        except Exception as e:
            handler._log_error(e, request.path_info, 'ErrorReportingMiddleware')
            if hasattr(request, 'user') and request.user.is_staff and settings.DEBUG:
                raise
            from django.shortcuts import render
            tb = traceback.format_exc()
            logger.error(f'Unhandled exception in {request.path_info}\n{tb}')
            return render(request, '500.html', status=500)


def custom_error_handler_404(request, exception):
    from django.shortcuts import render
    return render(request, '404.html', status=404)


def custom_error_handler_500(request):
    from django.shortcuts import render
    return render(request, '500.html', status=500)


def custom_error_handler_403(request, exception):
    from django.shortcuts import render
    return render(request, '403.html', status=403)


def custom_error_handler_400(request, exception):
    from django.shortcuts import render
    return render(request, '400.html', {'error': str(exception)}, status=400)


class EmailNotificationHandler:
    def __init__(self):
        self.enabled = False
        self.recipients = []
        self._load_config()

    def _load_config(self):
        try:
            from django.conf import settings as dj_settings
            self.enabled = getattr(dj_settings, 'ERROR_NOTIFICATION_ENABLED', False)
            self.recipients = getattr(dj_settings, 'ERROR_NOTIFICATION_RECIPIENTS', [])
        except Exception:
            pass

    def send_error_notification(self, subject, error_msg, traceback_str):
        if not self.enabled or not self.recipients:
            return
        try:
            from django.core.mail import send_mail
            body = f"""
Error Report
============
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Error: {error_msg}

Traceback:
{traceback_str}
            """
            send_mail(
                subject=f'[NCR ERROR] {subject}',
                message=body,
                from_email=None,
                recipient_list=self.recipients,
                fail_silently=True,
            )
        except Exception:
            logger.warning('Failed to send error notification email')


email_notifier = EmailNotificationHandler()
