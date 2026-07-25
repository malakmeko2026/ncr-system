import re, json, hashlib, time, logging, ipaddress, os
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from django.http import HttpResponse, JsonResponse, HttpResponseForbidden
from django.conf import settings
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import redirect

BASE_DIR = Path(__file__).resolve().parent.parent
logger = logging.getLogger('ncr.security')
SECURITY_LOG = BASE_DIR / 'logs' / 'security.log'

if not logger.handlers:
    _file_handler = logging.FileHandler(SECURITY_LOG, encoding='utf-8')
    _file_handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
    logger.addHandler(_file_handler)
    logger.setLevel(logging.WARNING)


BANNED_IPS_FILE = BASE_DIR / 'logs' / 'banned_ips.json'
FAILED_LOGINS_FILE = BASE_DIR / 'logs' / 'failed_logins.json'
MAX_FAILED_LOGINS = 10
BAN_DURATION_SECONDS = 3600


def _load_json(path):
    if not path.exists():
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _save_json(path, data):
    os.makedirs(path.parent, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _get_client_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '127.0.0.1')


class IPBanManager:
    def __init__(self):
        self._banned = None
        self._failures = None

    def _load(self):
        if self._banned is None:
            self._banned = _load_json(BANNED_IPS_FILE)
        if self._failures is None:
            self._failures = _load_json(FAILED_LOGINS_FILE)

    def _save_banned(self):
        _save_json(BANNED_IPS_FILE, self._banned)

    def _save_failures(self):
        _save_json(FAILED_LOGINS_FILE, self._failures)

    def is_banned(self, ip):
        self._load()
        ban_info = self._banned.get(ip)
        if not ban_info:
            return False
        ban_until = ban_info.get('until', 0)
        if time.time() > ban_until:
            del self._banned[ip]
            self._save_banned()
            logger.warning(f'IP {ip} ban expired, removed from ban list')
            return False
        return True

    def record_failed_login(self, ip):
        self._load()
        now = time.time()
        if ip not in self._failures:
            self._failures[ip] = []
        cutoff = now - 3600
        self._failures[ip] = [t for t in self._failures[ip] if t > cutoff]
        self._failures[ip].append(now)
        fail_count = len(self._failures[ip])
        self._save_failures()

        if fail_count >= MAX_FAILED_LOGINS:
            self._banned[ip] = {
                'until': now + BAN_DURATION_SECONDS,
                'reason': f'{fail_count} failed logins in 1 hour',
                'banned_at': datetime.now().isoformat(),
            }
            self._save_banned()
            logger.warning(f'IP {ip} BANNED for {BAN_DURATION_SECONDS}s due to {fail_count} failed logins')
            return True
        return False

    def clear_failures(self, ip):
        self._load()
        self._failures.pop(ip, None)
        self._save_failures()

    def unban(self, ip):
        self._load()
        self._banned.pop(ip, None)
        self._failures.pop(ip, None)
        self._save_banned()
        self._save_failures()

    def get_banned_ips(self):
        self._load()
        now = time.time()
        return {ip: info for ip, info in self._banned.items() if info.get('until', 0) > now}


ip_ban_manager = IPBanManager()


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = _get_client_ip(request)
        if ip_ban_manager.is_banned(ip):
            logger.warning(f'Banned IP attempted access: {ip} {request.path_info}')
            return HttpResponseForbidden('Access denied')
        response = self.get_response(request)
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-XSS-Protection'] = '1; mode=block'
        response['X-Frame-Options'] = 'DENY'
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response['Content-Security-Policy'] = "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net https://code.jquery.com 'unsafe-inline'; style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; img-src 'self' data:; font-src 'self' https://cdn.jsdelivr.net; connect-src 'self' https://cdn.jsdelivr.net"
        if not settings.DEBUG:
            response['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
            response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response['X-Powered-By'] = ''
        return response


class IPBanMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self._bypass_paths = ['/accounts/login/', '/static/', '/media/']

    def __call__(self, request):
        ip = _get_client_ip(request)
        if ip_ban_manager.is_banned(ip):
            is_bypass = any(request.path_info.startswith(p) for p in self._bypass_paths)
            if not is_bypass:
                logger.warning(f'Banned IP {ip} blocked from {request.path_info}')
                return HttpResponseForbidden(
                    '<h1>تم حظر عنوان IP الخاص بك</h1>'
                    '<p>تم حظر عنوان IP الخاص بك بسبب محاولات وصول مشبوهة. يرجى المحاولة لاحقاً.</p>'
                    '<hr><h1>Your IP has been blocked</h1>'
                    '<p>Your IP address has been blocked due to suspicious activity. Please try again later.</p>',
                    content_type='text/html; charset=utf-8'
                )
        return self.get_response(request)


class RateLimiter:
    def __init__(self, max_requests=30, window_seconds=60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.store = {}

    def _key(self, request):
        ip = _get_client_ip(request)
        path = request.path_info
        return f'{ip}:{path}'

    def is_allowed(self, request):
        key = self._key(request)
        now = time.time()
        if key not in self.store:
            self.store[key] = []
        self.store[key] = [t for t in self.store[key] if now - t < self.window_seconds]
        if len(self.store[key]) >= self.max_requests:
            logger.warning(f'Rate limit exceeded: {key}')
            return False
        self.store[key].append(now)
        return True

    def reset(self, request):
        key = self._key(request)
        self.store.pop(key, None)


rate_limiter = RateLimiter()
login_limiter = RateLimiter(max_requests=5, window_seconds=60)


def rate_limit(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not rate_limiter.is_allowed(request):
            return JsonResponse(
                {'error': 'طلبات كثيرة جداً. يرجى المحاولة لاحقاً.'},
                status=429
            )
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def login_rate_limit(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.method == 'POST':
            ip = _get_client_ip(request)
            if ip_ban_manager.is_banned(ip):
                logger.warning(f'Banned IP {ip} attempted login')
                messages.error(request, 'تم حظر عنوان IP الخاص بك. يرجى المحاولة لاحقاً.')
                return redirect('accounts:login')
            if not login_limiter.is_allowed(request):
                logger.warning(f'Brute force attempt from {ip}')
                messages.error(request, 'محاولات تسجيل دخول كثيرة جداً. يرجى الانتظار دقيقة واحدة.')
                return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def rotate_csrf_on_login(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        response = view_func(request, *args, **kwargs)
        if request.method == 'POST' and request.user.is_authenticated:
            from django.middleware.csrf import rotate_token
            rotate_token(request)
        return response
    return _wrapped_view


class InputSanitizer:
    HTML_TAGS = re.compile(r'<[^>]*>')
    SCRIPT_PATTERN = re.compile(r'<script[^>]*>.*?</script>', re.IGNORECASE | re.DOTALL)
    ON_EVENT = re.compile(r'\bon\w+\s*=', re.IGNORECASE)
    SQL_INJECTION = re.compile(r"('|--|;|/\*|\*/|\bOR\b|\bAND\b|\bUNION\b|\bSELECT\b|\bDROP\b|\bDELETE\b|\bINSERT\b)", re.IGNORECASE)
    SUSPICIOUS_CHARS = re.compile(r'[<>\"\'{}|^~`\x00-\x1f]')

    @classmethod
    def strip_html(cls, value):
        if not isinstance(value, str):
            return value
        value = cls.SCRIPT_PATTERN.sub('', value)
        value = cls.HTML_TAGS.sub('', value)
        return value

    @classmethod
    def sanitize(cls, value, max_length=None):
        if not isinstance(value, str):
            return value
        value = cls.strip_html(value)
        value = cls.ON_EVENT.sub('', value)
        if max_length and len(value) > max_length:
            value = value[:max_length]
        return value.strip()

    @classmethod
    def sanitize_all(cls, data, max_length=500):
        if isinstance(data, dict):
            return {k: cls.sanitize(v, max_length) if isinstance(v, str) else v for k, v in data.items()}
        if isinstance(data, str):
            return cls.sanitize(data, max_length)
        return data

    @classmethod
    def has_suspicious_chars(cls, value):
        if not isinstance(value, str):
            return False
        return bool(cls.SUSPICIOUS_CHARS.search(value))

    @classmethod
    def has_sql_injection(cls, value):
        if not isinstance(value, str):
            return False
        return bool(cls.SQL_INJECTION.search(value))

    @classmethod
    def sanitize_filename(cls, filename):
        if not filename:
            return 'file'
        name = re.sub(r'[^\w\.\-]', '_', filename)
        name = re.sub(r'\.\.+', '.', name)
        allowed = {'.xlsx', '.xls', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.csv'}
        ext = Path(name).suffix.lower()
        if ext not in allowed:
            name = Path(name).stem + '.bin'
        return name


class SecurityAudit:
    @staticmethod
    def log_security_event(user, action, detail, request=None):
        ip = ''
        if request:
            xff = request.META.get('HTTP_X_FORWARDED_FOR')
            ip = (xff.split(',')[0] if xff else request.META.get('REMOTE_ADDR', '')).strip()
        logger.warning(
            f'[SECURITY] user={user} action={action} detail={detail} ip={ip}'
        )

    @staticmethod
    def log_failed_login(username, request=None):
        ip = ''
        if request:
            xff = request.META.get('HTTP_X_FORWARDED_FOR')
            ip = (xff.split(',')[0] if xff else request.META.get('REMOTE_ADDR', '')).strip()
        logger.warning(
            f'[FAILED_LOGIN] username={username} ip={ip}'
        )
        ip_ban_manager.record_failed_login(ip)

    @staticmethod
    def log_suspicious_request(request, reason):
        ip = ''
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = (xff.split(',')[0] if xff else request.META.get('REMOTE_ADDR', '')).strip()
        user = request.user.username if request.user.is_authenticated else 'anonymous'
        logger.warning(
            f'[SUSPICIOUS] user={user} ip={ip} path={request.path_info} reason={reason}'
        )


class SQLInjectionMiddleware:
    SENSITIVE_PATHS = ['/ncr/', '/settings/', '/api/', '/reports/']

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if any(request.path_info.startswith(p) for p in self.SENSITIVE_PATHS):
            for key, value in request.GET.items():
                if isinstance(value, str) and InputSanitizer.has_sql_injection(value):
                    SecurityAudit.log_suspicious_request(request, f'SQL injection attempt in {key}={value}')
                    return HttpResponseForbidden('Invalid request')
                if isinstance(value, str) and InputSanitizer.has_suspicious_chars(value):
                    SecurityAudit.log_suspicious_request(request, f'Suspicious chars in {key}={value}')
                    return HttpResponseForbidden('Invalid request')
            for key, value in request.POST.items():
                if isinstance(value, str) and InputSanitizer.has_sql_injection(value):
                    SecurityAudit.log_suspicious_request(request, f'SQL injection attempt (POST) in {key}={value}')
                    return HttpResponseForbidden('Invalid request')
        response = self.get_response(request)
        return response


class SessionSecurityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if hasattr(request, 'user') and request.user.is_authenticated:
            digest = self._get_digest(request)
            stored = request.session.get('_user_agent_hash')
            if stored and stored != digest:
                SecurityAudit.log_security_event(
                    request.user.username, 'SESSION_HIJACK_ATTEMPT',
                    'User-Agent/IP changed', request
                )
                from django.contrib.auth import logout
                logout(request)
                return redirect('accounts:login')
            request.session['_user_agent_hash'] = digest
        response = self.get_response(request)
        return response

    def _get_digest(self, request):
        ua = request.META.get('HTTP_USER_AGENT', '')
        ip = request.META.get('REMOTE_ADDR', '')
        return hashlib.sha256(f'{ua}|{ip}'.encode()).hexdigest()


class DataValidationMiddleware:
    MAX_BODY_SIZE = 10 * 1024 * 1024

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in ('POST', 'PUT', 'PATCH'):
            content_length = request.META.get('CONTENT_LENGTH')
            if content_length:
                try:
                    size = int(content_length)
                    if size > self.MAX_BODY_SIZE:
                        SecurityAudit.log_suspicious_request(request, f'Request too large: {size} bytes')
                        return JsonResponse({'error': 'Request too large'}, status=413)
                except (ValueError, TypeError):
                    pass
        return self.get_response(request)


def sanitize_input(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.method in ('POST', 'PUT', 'PATCH'):
            post = request.POST.copy()
            sanitized = InputSanitizer.sanitize_all(dict(post))
            class SanitizedQueryDict:
                def get(self, k, d=None): return sanitized.get(k, d)
                def __getitem__(self, k): return sanitized[k]
                def __contains__(self, k): return k in sanitized
                def __iter__(self): return iter(sanitized)
                def __len__(self): return len(sanitized)
                def __bool__(self): return bool(sanitized)
                def items(self): return sanitized.items()
                def keys(self): return sanitized.keys()
                def values(self): return sanitized.values()
                def getlist(self, k): return [sanitized[k]] if k in sanitized else []
                def __copy__(self): return self
                def copy(self): return self
            request.POST = SanitizedQueryDict()
        return view_func(request, *args, **kwargs)
    return _wrapped_view


class SecureFileUploadMiddleware:
    ALLOWED_MIME_TYPES = {
        'application/pdf': '.pdf',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
        'application/vnd.ms-excel': '.xls',
        'image/png': '.png',
        'image/jpeg': '.jpg',
        'image/gif': '.gif',
        'text/csv': '.csv',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.FILES:
            for field_name, uploaded_file in request.FILES.items():
                if uploaded_file.size > 10 * 1024 * 1024:
                    SecurityAudit.log_suspicious_request(
                        request, f'File too large: {field_name} ({uploaded_file.size} bytes)'
                    )
                    return JsonResponse({'error': f'File {field_name} exceeds 10MB limit'}, status=413)
                ext = Path(uploaded_file.name).suffix.lower()
                if ext not in self.ALLOWED_MIME_TYPES.values():
                    SecurityAudit.log_suspicious_request(
                        request, f'Disallowed file type: {field_name} ({ext})'
                    )
                    return JsonResponse({'error': f'File type {ext} not allowed'}, status=415)
        return self.get_response(request)


class SecurityCheckMixin:
    SECURITY_CHECKS = []

    @classmethod
    def register(cls, name, severity, check_fn):
        cls.SECURITY_CHECKS.append({
            'name': name, 'severity': severity, 'check': check_fn
        })

    @classmethod
    def run_all(cls):
        results = []
        for check in cls.SECURITY_CHECKS:
            try:
                result = check['check']()
                results.append({
                    'name': check['name'],
                    'severity': check['severity'],
                    'status': 'PASS' if result['ok'] else 'FAIL',
                    'message': result.get('message', ''),
                })
            except Exception as e:
                results.append({
                    'name': check['name'],
                    'severity': check['severity'],
                    'status': 'ERROR',
                    'message': str(e),
                })
        return results


def build_security_report():
    results = SecurityCheckMixin.run_all()
    passed = sum(1 for r in results if r['status'] == 'PASS')
    failed = sum(1 for r in results if r['status'] != 'PASS')

    lines = []
    lines.append('=' * 60)
    lines.append('  SECURITY AUDIT REPORT')
    lines.append(f'  Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    lines.append('=' * 60)
    lines.append('')
    for r in results:
        icon = {'PASS': '[PASS]', 'FAIL': '[FAIL]', 'ERROR': '[ERROR]'}.get(r['status'], '[?]')
        lines.append(f'  {icon} [{r["severity"]}] {r["name"]}')
        if r['message']:
            lines.append(f'         {r["message"]}')
    lines.append('')
    lines.append('-' * 60)
    lines.append(f'  Passed: {passed} / {len(results)}')
    lines.append(f'  Failed: {failed} / {len(results)}')
    lines.append('=' * 60)
    return '\n'.join(lines), results
