#!/usr/bin/env python
"""
NCR - نظام إدارة عدم المطابقة
========================================
الاستخدام:  python run.py              # تشغيل الخادم
            python run.py --test       # تشغيل الاختبارات ثم الخادم
            python run.py --testonly   # تشغيل الاختبارات فقط
            python run.py --check      # فحص صحة النظام
            python run.py --audit      # تدقيق النظام
            python run.py --fix        # إصلاح المشاكل تلقائياً
"""
import os, sys, subprocess, time, webbrowser, argparse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / "venv" / "Scripts" / "python.exe"


def print_banner():
    print("=" * 55)
    print("  NCR  -  نظام إدارة عدم المطابقة")
    print("=" * 55)
    print()


def run_manage(*args):
    return subprocess.run(
        [str(VENV_PYTHON), "manage.py", *args],
        cwd=BASE_DIR, capture_output=True, text=True,
    )


def compile_translations():
    print("[1/4] جاري ترجمة ملفات اللغة...")
    try:
        import polib
        po = polib.pofile(str(BASE_DIR / "locale" / "ar" / "LC_MESSAGES" / "django.po"))
        po.save_as_mofile(str(BASE_DIR / "locale" / "ar" / "LC_MESSAGES" / "django.mo"))
        print(f"  [OK] تم ترجمة {len(po)} رسالة")
    except Exception as e:
        print(f"  [تحذير] فشلت ترجمة ملفات اللغة - {e}")
    print()


def run_tests():
    print("[2/4] جاري تشغيل الاختبارات...\n")
    result = subprocess.run(
        [str(VENV_PYTHON), "manage.py", "test", "--verbosity", "1"],
        cwd=BASE_DIR,
    )
    if result.returncode != 0:
        print("\n  [فشل] بعض الاختبارات فشلت! راجع الأخطاء أعلاه.")
        return False
    print("\n  [OK] جميع الاختبارات نجحت")
    return True


def setup_database():
    if not (BASE_DIR / "db.sqlite3").exists():
        print("[3/4] قاعدة البيانات غير موجودة - جاري إنشائها...")
        r = run_manage("migrate")
        if r.returncode != 0:
            print(f"  [فشل] فشل إنشاء قاعدة البيانات:\n{r.stderr}")
            return False
        r2 = run_manage("createsuperuser", "--username", "admin",
                        "--email", "admin@example.com", "--noinput")
        if r2.returncode != 0 and "already exists" not in r2.stderr:
            print("  [تحذير] لم يتم إنشاء المشرف (قد يكون موجوداً)")
        seed = BASE_DIR / "seed.py"
        if seed.exists():
            run_manage("seed_ncr")
        print("  [OK] قاعدة البيانات جاهزة")
    return True


def run_system_check():
    print("[فحص النظام] جاري فحص صحة النظام...\n")
    try:
        sys.path.insert(0, str(BASE_DIR))
        from services.system_check import run_system_check as checker
        report, checker_obj = checker()
        print(report)
        if checker_obj.issues:
            return False
        return True
    except Exception as e:
        print(f"  [فشل] فشل فحص النظام: {e}")
        return False


def run_system_audit():
    print("[تدقيق النظام] جاري تدقيق البيانات...\n")
    result = run_manage("audit_system")
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    return result.returncode == 0


def run_auto_fix():
    print("[إصلاح تلقائي] جاري إصلاح المشاكل الشائعة...\n")
    fixed = 0

    # Fix 1: Ensure logs directory
    log_dir = BASE_DIR / "logs"
    if not log_dir.exists():
        log_dir.mkdir(parents=True)
        print("  [تم] تم إنشاء مجلد logs/")
        fixed += 1

    # Fix 2: Ensure backups directory
    backup_dir = BASE_DIR / "backups"
    if not backup_dir.exists():
        backup_dir.mkdir(parents=True)
        print("  [تم] تم إنشاء مجلد backups/")
        fixed += 1

    # Fix 3: Ensure media directory
    media_dir = BASE_DIR / "media"
    if not media_dir.exists():
        media_dir.mkdir(parents=True)
        print("  [تم] تم إنشاء مجلد media/")
        fixed += 1

    # Fix 4: Ensure staticfiles directory
    sf_dir = BASE_DIR / "staticfiles"
    if not sf_dir.exists():
        sf_dir.mkdir(parents=True)
        print("  [تم] تم إنشاء مجلد staticfiles/")
        fixed += 1

    # Fix 5: Compile translations if .mo missing
    mo_path = BASE_DIR / "locale" / "ar" / "LC_MESSAGES" / "django.mo"
    if not mo_path.exists():
        compile_translations()
        print("  [تم] تم ترجمة ملفات اللغة")
        fixed += 1

    # Fix 6: Run missing migrations
    print("  [فحص] جاري تشغيل الترحيلات...")
    r = run_manage("migrate")
    if r.returncode == 0:
        print("  [تم] تم تطبيق الترحيلات")
    else:
        print(f"  [تحذير] مشكلة في الترحيلات: {r.stderr[:200]}")

    # Fix 7: Collect static files
    print("  [فحص] جاري جمع الملفات الثابتة...")
    r = run_manage("collectstatic", "--noinput", "--clear")
    if r.returncode == 0:
        print("  [تم] تم جمع الملفات الثابتة")
        fixed += 1
    else:
        print(f"  [تحذير] مشكلة في جمع الملفات الثابتة: {r.stderr[:200]}")

    # Fix 8: Recalculate stage data
    print("  [فحص] جاري إعادة حساب المراحل...")
    r = run_manage("recalc_stages")
    if r.returncode == 0:
        print("  [تم] تم إعادة حساب بيانات المراحل")
        fixed += 1

    print(f"\n[تم] الإصلاح التلقائي: تم إصلاح {fixed} مشكلة")
    return True


def start_server():
    print("[4/4] بدء تشغيل الخادم...\n")
    import socket
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
        network_url = f"http://{local_ip}:8000"
    except Exception:
        network_url = "http://[your-ip]:8000"
    print("=" * 55)
    print("  الخادم يعمل على:  http://localhost:8000")
    print("  الشبكة المحلية:   " + network_url)
    print("  الإعدادات:        http://localhost:8000/settings/")
    print("  اضغط Ctrl+C للإيقاف")
    print("=" * 55)
    print()
    webbrowser.open("http://localhost:8000/")
    time.sleep(2)
    try:
        subprocess.run(
            [str(VENV_PYTHON), "manage.py", "runserver", "0.0.0.0:8000"],
            cwd=BASE_DIR,
        )
    except KeyboardInterrupt:
        print("\n[تم] إيقاف الخادم")


def main():
    parser = argparse.ArgumentParser(description="نظام إدارة عدم المطابقة")
    parser.add_argument("--test", action="store_true", help="تشغيل الاختبارات ثم الخادم")
    parser.add_argument("--testonly", action="store_true", help="تشغيل الاختبارات فقط")
    parser.add_argument("--check", action="store_true", help="فحص صحة النظام")
    parser.add_argument("--audit", action="store_true", help="تدقيق النظام")
    parser.add_argument("--fix", action="store_true", help="إصلاح المشاكل تلقائياً")
    args = parser.parse_args()

    os.environ.setdefault("USE_SQLITE", "true")
    os.chdir(BASE_DIR)
    print_banner()

    if args.check:
        run_system_check()
        return

    if args.audit:
        run_system_audit()
        return

    if args.fix:
        run_auto_fix()
        return

    compile_translations()

    if args.testonly:
        run_tests()
        return

    if not setup_database():
        sys.exit(1)

    if args.test:
        ok = run_tests()
        if not ok:
            print("\n[تحذير] لا تزال هناك أخطاء. هل تريد متابعة تشغيل الخادم؟ (Y/n) ", end="")
            ans = input().strip().lower()
            if ans == "n":
                print("[تم] الإلغاء")
                return

    start_server()


if __name__ == "__main__":
    main()
