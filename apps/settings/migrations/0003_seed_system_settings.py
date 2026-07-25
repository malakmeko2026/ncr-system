from django.db import migrations

def seed_settings(apps, schema_editor):
    SystemSetting = apps.get_model('settings', 'SystemSetting')

    settings_data = [
        # === Audit ===
        ('enable_audit_log', 'True', 'تفعيل سجل التدقيق', True, 'audit'),
        ('auto_purge_log_days', '0', 'حذف سجل التدقيق الأقدم من X يوم (0 = إيقاف)', True, 'audit'),

        # === Performance ===
        ('items_per_page', '25', 'عدد العناصر في الصفحة (NCR، تقارير)', True, 'performance'),
        ('dashboard_refresh_seconds', '0', 'تحديث لوحة التحكم تلقائياً (ثوانٍ، 0 = إيقاف)', True, 'performance'),
        ('enable_priority_auto_assign', 'True', 'تعيين الأولوية تلقائياً', True, 'performance'),

        # === Security ===
        ('session_timeout_minutes', '0', 'مهلة الجلسة بالدقائق (0 = بدون مهلة)', True, 'security'),
        ('maintenance_mode', 'False', 'وضع الصيانة (يمنع وصول غير المشرفين)', True, 'security'),

        # === General ===
        ('default_ncr_status', 'OPEN', 'الحالة الافتراضية عند إنشاء NCR', True, 'general'),
        ('date_format', 'Y-m-d', 'تنسيق التاريخ', True, 'general'),
        ('site_name', 'نظام NCR', 'اسم الموقع الظاهر في العنوان', True, 'general'),
        ('items_per_page_options', '10,25,50,100', 'خيارات عدد العناصر (مفصولة بفواصل)', True, 'general'),
        ('timezone', 'Asia/Riyadh', 'المنطقة الزمنية الافتراضية', True, 'general'),
        ('enable_user_registration', 'False', 'تفعيل تسجيل المستخدمين الذاتي', True, 'general'),

        # === Appearance ===
        ('app_theme', 'light', 'السمة الافتراضية (light/dark)', True, 'appearance'),
    ]

    for key, value, desc, is_public, category in settings_data:
        SystemSetting.objects.update_or_create(
            key=key,
            defaults={
                'value': value,
                'description': desc,
                'is_public': is_public,
                'category': category,
            }
        )


def reverse_seed(apps, schema_editor):
    SystemSetting = apps.get_model('settings', 'SystemSetting')
    SystemSetting.objects.filter(
        key__in=[
            'site_name', 'maintenance_mode', 'items_per_page_options',
            'timezone', 'enable_user_registration', 'app_theme',
        ]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('settings', '0002_alter_systemsetting_options_systemsetting_category'),
    ]

    operations = [
        migrations.RunPython(seed_settings, reverse_seed),
    ]
