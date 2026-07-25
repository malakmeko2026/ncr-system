import os, sys, base64, json, hashlib
from pathlib import Path

try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2
    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / '.env'
ENV_ENCRYPTED = BASE_DIR / '.env.encrypted'
KEY_FILE = BASE_DIR / '.env.key'


class EnvManager:
    @staticmethod
    def _derive_key_simple(master_password):
        return hashlib.sha256(master_password.encode()).hexdigest()[:32]

    @classmethod
    def _ensure_crypto(cls):
        if not HAS_CRYPTOGRAPHY:
            print('تحذير: حزمة cryptography غير مثبتة. قم بالتثبيت: pip install cryptography cffi')
            print('الرجوع إلى حماية أبسط (أقل أماناً)')
        return HAS_CRYPTOGRAPHY

    @staticmethod
    def _derive_key(master_password):
        if HAS_CRYPTOGRAPHY:
            password = master_password.encode()
            salt = b'ncr_system_salt_2026'
            kdf = PBKDF2(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            return base64.urlsafe_b64encode(kdf.derive(password))
        return hashlib.sha256(master_password.encode()).hexdigest()

    @classmethod
    def encrypt_env(cls, master_password):
        if not ENV_FILE.exists():
            print('خطأ: ملف .env غير موجود')
            return False
        cls._ensure_crypto()
        if HAS_CRYPTOGRAPHY:
            key = cls._derive_key(master_password)
            f = Fernet(key)
            content = ENV_FILE.read_bytes()
            encrypted = f.encrypt(content)
        else:
            content = ENV_FILE.read_text(encoding='utf-8')
            encrypted = cls._xor_obfuscate(content, master_password).encode()
        ENV_ENCRYPTED.write_bytes(encrypted)
        KEY_FILE.write_text(master_password)
        print(f'[OK] تم تشفير .env -> {ENV_ENCRYPTED}')
        return True

    @classmethod
    def _xor_obfuscate(cls, text, key):
        key_bytes = key.encode()
        result = []
        for i, c in enumerate(text.encode('utf-8')):
            result.append(c ^ key_bytes[i % len(key_bytes)])
        import base64
        return base64.b64encode(bytes(result)).decode()

    @classmethod
    def _xor_deobfuscate(cls, encoded, key):
        import base64
        key_bytes = key.encode()
        raw = base64.b64decode(encoded)
        result = []
        for i, b in enumerate(raw):
            result.append(b ^ key_bytes[i % len(key_bytes)])
        return bytes(result).decode('utf-8')

    @classmethod
    def decrypt_env(cls, master_password=None):
        if not ENV_ENCRYPTED.exists():
            print('خطأ: لا يوجد ملف .env مشفر')
            return False
        if master_password is None:
            if KEY_FILE.exists():
                master_password = KEY_FILE.read_text().strip()
            else:
                print('خطأ: لا توجد كلمة مرور ولا ملف مفتاح')
                return False
        cls._ensure_crypto()
        try:
            encrypted = ENV_ENCRYPTED.read_bytes()
            if HAS_CRYPTOGRAPHY:
                key = cls._derive_key(master_password)
                f = Fernet(key)
                decrypted = f.decrypt(encrypted)
            else:
                decrypted = cls._xor_deobfuscate(encrypted.decode(), master_password).encode()
            ENV_FILE.write_bytes(decrypted)
            print(f'[OK] تم فك تشفير .env من {ENV_ENCRYPTED}')
            return True
        except Exception:
            print('خطأ: كلمة مرور خاطئة أو الملف تالف')
            return False

    @classmethod
    def rotate_secret_key(cls):
        from django.utils.crypto import get_random_string
        new_key = f'django-insecure-{get_random_string(50)}'
        if ENV_FILE.exists():
            content = ENV_FILE.read_text(encoding='utf-8')
            content_new = []
            rotated = False
            for line in content.splitlines():
                if line.startswith('SECRET_KEY='):
                    old = line.split('=', 1)[1]
                    content_new.append(f'SECRET_KEY={new_key}')
                    rotated = True
                    print(f'  [تم التدوير] SECRET_KEY: ...{old[-8:]} -> ...{new_key[-8:]}')
                else:
                    content_new.append(line)
            if rotated:
                ENV_FILE.write_text('\n'.join(content_new) + '\n', encoding='utf-8')
            else:
                with open(str(ENV_FILE), 'a') as f:
                    f.write(f'SECRET_KEY={new_key}\n')
                print(f'  [تمت الإضافة] SECRET_KEY={new_key}')
        return new_key

    @classmethod
    def validate_env(cls):
        issues = []
        if not ENV_FILE.exists():
            issues.append('خطأ: ملف .env غير موجود')
            return issues
        content = ENV_FILE.read_text(encoding='utf-8')
        secrets = {}
        for line in content.splitlines():
            line = line.strip()
            if line and '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                secrets[k.strip()] = v.strip()
        if secrets.get('SECRET_KEY', '').startswith('django-insecure-') and 'change-me' in secrets.get('SECRET_KEY', ''):
            issues.append('عالية: SECRET_KEY هي القيمة الافتراضية غير الآمنة')
        if secrets.get('DEBUG', '').lower() == 'true':
            issues.append('متوسطة: DEBUG=True لا ينبغي استخدامها في الإنتاج')
        if not secrets.get('SECRET_KEY'):
            issues.append('عالية: SECRET_KEY غير مضبوط')
        if len(secrets.get('SECRET_KEY', '')) < 30:
            issues.append('متوسطة: SECRET_KEY قصيرة جداً')
        for key in ('DB_PASSWORD', 'SECRET_KEY', 'EMAIL_HOST_PASSWORD'):
            val = secrets.get(key, '')
            if val and val in ('123456', 'password', 'admin', 'secret'):
                issues.append(f'عالية: {key} تستخدم كلمة مرور ضعيفة/شائعة')
        if secrets.get('DB_PASSWORD', '') == '123456' and secrets.get('DB_USER', '') == 'postgres':
            issues.append('عالية: بيانات PostgreSQL الافتراضية قيد الاستخدام')
        return issues

    @classmethod
    def generate_strong_key(cls):
        from django.utils.crypto import get_random_string
        return get_random_string(64)

    @classmethod
    def fix_env_security(cls):
        fixes = []
        if not ENV_FILE.exists():
            return fixes
        content = ENV_FILE.read_text(encoding='utf-8')
        lines = content.splitlines()
        new_lines = []
        changes = {}
        for line in lines:
            line_stripped = line.strip()
            if line_stripped.startswith('SECRET_KEY='):
                val = line.split('=', 1)[1].strip().strip('"').strip("'")
                if 'change-me' in val:
                    changes['SECRET_KEY'] = cls.generate_strong_key()
                    new_lines.append(f'SECRET_KEY={changes["SECRET_KEY"]}')
                    fixes.append('تم تدوير SECRET_KEY من القيمة الافتراضية إلى مفتاح قوي')
                    continue
            if line_stripped.startswith('ALLOWED_HOSTS='):
                val = line.split('=', 1)[1].strip().strip('"').strip("'")
                if val == '*':
                    changes['ALLOWED_HOSTS'] = 'localhost,127.0.0.1'
                    new_lines.append(f'ALLOWED_HOSTS={changes["ALLOWED_HOSTS"]}')
                    fixes.append('تم تغيير ALLOWED_HOSTS من * إلى localhost,127.0.0.1')
                    continue
            new_lines.append(line)
        if changes:
            ENV_FILE.write_text('\n'.join(new_lines) + '\n', encoding='utf-8')
        return fixes


if __name__ == '__main__':
    action = sys.argv[1] if len(sys.argv) > 1 else 'validate'
    if action == 'validate':
        issues = EnvManager.validate_env()
        if issues:
            for i in issues:
                print(f'  [X] {i}')
        else:
            print('[OK] لا توجد مشاكل')
    elif action == 'fix':
        fixes = EnvManager.fix_env_security()
        if fixes:
            for f in fixes:
                print(f'  [تم] {f}')
        else:
            print('[OK] لا يوجد شيء للإصلاح')
    elif action == 'rotate_key':
        EnvManager.rotate_secret_key()
        print('[OK] تم تدوير المفتاح')
    else:
        print(f'الاستخدام: python {__file__} [validate|fix|rotate_key]')
