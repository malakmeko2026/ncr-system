SECURITY_MIDDLEWARE = [
    'services.security.IPBanMiddleware',
    'services.security.SecurityHeadersMiddleware',
    'services.security.SessionSecurityMiddleware',
    'services.security.SQLInjectionMiddleware',
    'services.security.DataValidationMiddleware',
    'services.security.SecureFileUploadMiddleware',
]

SECURITY_SETTINGS = {
    'RATE_LIMIT': {
        'MAX_REQUESTS': 30,
        'WINDOW_SECONDS': 60,
    },
    'LOGIN_RATE_LIMIT': {
        'MAX_REQUESTS': 5,
        'WINDOW_SECONDS': 60,
    },
    'MAX_UPLOAD_SIZE': 10 * 1024 * 1024,
    'ALLOWED_UPLOAD_EXTENSIONS': {'.xlsx', '.xls', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.csv'},
    'MAX_FAILED_LOGINS': 10,
    'BAN_DURATION_SECONDS': 3600,
    'SESSION': {
        'SESSION_COOKIE_HTTPONLY': True,
        'SESSION_COOKIE_SAMESITE': 'Lax',
        'SESSION_COOKIE_SECURE': False,
        'SESSION_EXPIRE_AT_BROWSER_CLOSE': True,
        'SESSION_COOKIE_AGE': 28800,
    },
    'CSRF': {
        'CSRF_COOKIE_HTTPONLY': True,
        'CSRF_COOKIE_SAMESITE': 'Lax',
        'CSRF_COOKIE_SECURE': False,
        'CSRF_USE_SESSIONS': True,
    },
    'SECRET_KEY_MIN_LENGTH': 40,
    'ENFORCE_HTTPS': False,
}
