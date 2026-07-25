# نظام NCR - توثيق شامل
## NCR (Non-Conformance Report) Management System

---

## 1. نظرة عامة على النظام

```
NCR - نظام إدارة عدم المطابقة (Non-Conformance Report)
==========================================================
    Django 6.0.6  |  SQLite / SQL Server / PostgreSQL  |  Bootstrap 5 RTL
    Python 3.12+  |  Celery + Redis  |  REST API (DRF)
```

### التقنيات المستخدمة
| التقنية | الإصدار |
|----------|---------|
| Django | 6.0.6 |
| Python | 3.12+ |
| قاعدة البيانات | SQLite (تطوير) / SQL Server / PostgreSQL |
| الواجهة | Bootstrap 5.3 RTL, Select2 |
| API | Django REST Framework |
| المهام المجدولة | Celery + Redis |
| التقارير | xhtml2pdf, openpyxl, ReportLab |
| الأمان | Rate Limiting, IP Ban, CSRF, SQL Injection Protection |
| QR Code | qrcode library |
| اللغة | Arabic / English (i18n) |
| التوثيق | django-crispy-forms + crispy-bootstrap5 |

---

## 2. هيكل قاعدة البيانات (ERD)

### 2.1 نموذج المستخدمين والصلاحيات

```
┌─────────────────────┐       ┌─────────────────────┐
│        Role         │       │        User         │
│─────────────────────│       │─────────────────────│
│ PK: code (Char30)   │──┐    │ PK: id (Auto)       │
│ name (Char100)      │  │    │ username, email      │
│ name_ar (Char100)   │  │    │ password             │
│ is_active (Bool)    │  │    │ first_name, last_name │
│ order (Int)         │  │    │ phone (Char20)        │
└─────────────────────┘  │    │ department (Char100)  │
                         └────│ FK: role → Role       │
┌─────────────────────────┐   │ can_approve_quality    │
│  UserPermissionOverride │   │ can_approve_project    │
│─────────────────────────│   │ can_approve_direct     │
│ PK: id                  │   │ can_edit_quality_details│
│ FK: user → User         │   └───────────────────────┘
│ category (MODULE/WIDGET)│
│ key (Char50)            │   ┌─────────────────────────┐
│ value (Bool)            │   │  ModulePermission       │
│ UNIQUE(user,category,key)│  │─────────────────────────│
└─────────────────────────┘   │ FK: role → Role         │
                              │ module (DASHBOARD/NCR_LIST/REPORTS) │
┌─────────────────────────┐   │ can_access (Bool)        │
│ QualityApprovalPermission│  │ UNIQUE(role, module)     │
│─────────────────────────│   └─────────────────────────┘
│ FK: role → Role         │
│ approval_type (3 types) │   ┌─────────────────────────┐
│ can_approve (Bool)      │   │  DashboardPermission    │
│ UNIQUE(role,type)       │   │─────────────────────────│
└─────────────────────────┘   │ FK: role → Role          │
                              │ widget (12 types)        │
                              │ can_view (Bool)          │
                              └─────────────────────────┘
```

### 2.2 نموذج سير العمل (Workflow)

```
┌───────────────────────┐     ┌─────────────────────┐
│    WorkflowStage      │     │   StagePermission   │
│───────────────────────│     │─────────────────────│
│ PK: id (Auto)         │──┐  │ FK: stage → Stage   │
│ name (Char100)        │  │  │ FK: role → Role     │
│ name_ar (Char100)     │  │  │ can_view (Bool)     │
│ planned_days (Int)    │  │  │ can_complete (Bool) │
│ order (Int, UNIQUE)   │  │  │ can_assign (Bool)   │
│ description (Text)    │  │  │ UNIQUE(stage, role) │
│ is_active (Bool)      │  │  └─────────────────────┘
│ assigned_roles (Char) │  │
└───────────────────────┘  │
                           │
                           │  ┌─────────────────────┐
                           └──│      NCRStage       │
                              │─────────────────────│
                              │ FK: ncr → NCR       │
                              │ FK: stage → Stage   │
                              │ FK: assigned_to → User │
                              │ start_date (DateTime) │
                              │ end_date (DateTime)   │
                              │ actual_days (Int)     │
                              │ delay_days (Int)      │
                              │ saved_days (Int)      │
                              │ efficiency (Float)    │
                              │ performance (6 types) │
                              │ is_completed (Bool)   │
                              │ UNIQUE(ncr, stage)    │
                              └───────────────────────┘
```

### 2.3 نموذج NCR الأساسي

```
┌───────────────────────────┐       ┌──────────────────────────┐
│           NCR             │       │    NCRQualityDetails     │
│───────────────────────────│       │──────────────────────────│
│ PK: id (Auto)             │──┐    │ PK: id (Auto)            │
│ ncr_number (Char50,UNIQUE)│  │    │ FK: ncr → NCR (OneToOne)│
│ old_number (Char50)       │  │    │ desc_1 to desc_15 (Text) │
│ project_name (Char255)    │  │    │ material_cost (Char100)  │
│ description (TextField)   │  │    │ responsible_person       │
│ FK: engineer → Engineer   │  │    │ responsible_departments  │
│ discovery_date (Date)     │  │    │ quality_manager_approved │
│ priority (4 levels)       │  │    │ project_manager_approved │
│ status (3 states)         │  │    │ direct_manager_approved  │
│ current_stage_order (Int) │  │    │ approved_by (3 FKs→User) │
│ total_delay_days (Int)    │  │    │ timestamps               │
│ total_saved_days (Int)    │  │    └──────────────────────────┘
│ created_by → User         │  │
│ qr_code (ImageField)      │  │    ┌──────────────────────────┐
│ timestamps                │  │    │       AuditLog           │
└───────────────────────────┘  │    │──────────────────────────│
                               │    │ PK: id (Auto)            │
┌───────────────────────────┐  │    │ FK: user → User          │
│        Engineer           │  │    │ FK: ncr → NCR            │
│───────────────────────────│  │    │ action (6 types)         │
│ PK: id (Auto)             │  │    │ description (Text)       │
│ name (Char100)            │◄─┤    │ created_at (DateTime)    │
│ phone (Char20)            │  │    └──────────────────────────┘
│ is_active (Bool)          │  │
└───────────────────────────┘  │    ┌──────────────────────────┐
                               │    │     PriorityLevel        │
┌───────────────────────────┐  │    │──────────────────────────│
│      SystemSetting        │  │    │ PK: priority (4 values)  │
│───────────────────────────│  │    │ name, name_ar            │
│ PK: key (Char100,UNIQUE)  │  │    │ min_delay_days (Int)     │
│ value (Text)              │  │    │ order, color             │
│ description (Char255)     │  │    └──────────────────────────┘
│ category (6 types)        │  │
│ is_public (Bool)          │  │
└───────────────────────────┘  │
                               │
```

---

## 3. دورة حياة NCR (Flowchart)

```
                        ┌─────────────┐
                        │  / (Root)   │
                        │  redirect   │
                        └──────┬──────┘
                               │
                  ┌────────────┴────────────┐
                  │  هل المستخدم مسجل دخول؟  │
                  │     ┌─────┐   ┌─────┐   │
                  │     │ لا  │   │  نعم│   │
                  └──────┬──┘   └──┬────┘   │
                         │         │        │
                  ┌──────▼──┐  ┌───▼───────┐
                  │  صفحة   │  │  لوحة      │
                  │  تسجيل  │  │  التحكم    │
                  │  الدخول │  └───┬───┬────┘
                  └─────────┘      │   │
                         ┌─────────┘   └──────────┐
                         │                        │
                    ┌────▼────┐             ┌─────▼─────┐
                    │ قائمة   │             │  التقارير  │
                    │ NCR     │             │            │
                    └────┬────┘             │- قائمة     │
                         │                  │- اكتشاف    │
              ┌──────────┼──────────┐       │- تصدير PDF │
              │          │          │       │- تصديرExcel│
         ┌────▼───┐ ┌───▼───┐ ┌───▼───┐   └────────────┘
         │ إنشاء  │ │ عرض   │ │ تعديل │
         │ NCR    │ │تفاصيل │ │ NCR   │
         └───┬────┘ └───┬───┘ └───────┘
             │          │
             │     ┌────▼──────────────┐
             │     │ إكمال المرحلة     │
             │     │ (Complete Stage)  │
             │     └────┬──────────────┘
             │          │
             │     ┌────▼──────────────┐
             │     │ تفاصيل الجودة     │
             └─────│ (Quality Details) │
                   └────┬──────────────┘
                        │
              ┌─────────┴──────────┐
              │  موافقات الجودة    │
              │  (3 مستويات)      │
              │                    │
         ┌────▼────┐  ┌────▼────┐  │
         │ مدير    │  │ مدير    │  │
         │ الجودة  │  │ المشروع │  │
         └─────────┘  └─────────┘  │
                           ┌───────▼─────┐
                           │  مدير مباشر │
                           └─────────────┘

═══════════════════════════════════════════════════
              صفحة الإعدادات (للمشرفين فقط)
═══════════════════════════════════════════════════
┌────────────────────────────────────────────────┐
│  المستخدمون │ المراحل │ الصلاحيات │ المهندسون  │
│            │         │           │             │
│  - إنشاء   │ - إنشاء │ - أدوار   │ - إنشاء     │
│  - تعديل   │ - تعديل │ - صلاحيات │ - تعديل     │
│  - حذف     │ - حذف   │   المراحل│ - حذف       │
│  - صلاحيات │         │ - صلاحيات │             │
│            │         │   الوحدات │  الأولويات  │
│  النسخ    │         │ - صلاحيات │  - إنشاء    │
│  الاحتياطي│         │   لوحة    │  - تعديل    │
│            │         │   التحكم  │  - حذف      │
│  صيانة    │         │ - صلاحيات │             │
│  النظام   │         │   الموافقة│  سجلات    │
│            │         │           │  المراجعة  │
└────────────────────────────────────────────────┘
```

### 3.1 مسار NCR التفصيلي

```
[إنشاء NCR]
    │
    ├─ يملأ: رقم NCR, اسم المشروع, الوصف, المهندس, تاريخ الاكتشاف, الأولوية
    │
    ├─ يتم إنشاء NCRStage تلقائياً لجميع مراحل سير العمل النشطة (كلها PENDING)
    │
    ▼
[عرض تفاصيل NCR]
    │
    ├─ يعرض: جميع بيانات NCR + جميع المراحل + QR Code + سجل التدقيق
    │
    ├─ [إكمال مرحلة]:
    │     │
    │     ├─ يحدد المستخدم المنوط به (assigned_to)
    │     ├─ يحدد تاريخ البداية والنهاية
    │     ├─ يكتب ملاحظات
    │     │
    │     ├─ يتم حساب آلياً:
    │     │     ├─ actual_days = end_date - start_date
    │     │     ├─ delay_days = max(0, actual_days - planned_days)
    │     │     ├─ saved_days = max(0, planned_days - actual_days)
    │     │     ├─ efficiency = (planned_days / actual_days) * 100
    │     │     └─ performance = EXCELLENT (≥90%) / GOOD (≥70%) / DELAYED (<70%)
    │     │
    │     ├─ يتم تحديث NCR تلقائياً:
    │     │     ├─ update_current_stage() → next stage
    │     │     ├─ update_status_from_stages():
    │     │     │     ├─ ALL PENDING          → OPEN
    │     │     │     ├─ SOME COMPLETED       → IN_PROGRESS
    │     │     │     └─ ALL COMPLETED        → CLOSED
    │     │     └─ update_priority_from_stages() → حسب PriorityLevel
    │     │
    │     └─ يتم تسجيل AuditLog: STAGE_COMPLETE
    │
    ├─ [تفاصيل الجودة]:
    │     │
    │     ├─ 15 حقل وصف (desc_1 إلى desc_15)
    │     ├─ التكلفة, الأقسام المسؤولة, الشخص المسؤول
    │     │
    │     └─ [الموافقات - 3 مستويات]:
    │           ├─ مدير الجودة (quality_manager_approved)
    │           ├─ مدير المشروع (project_manager_approved)
    │           └─ مدير مباشر (direct_manager_approved)
    │
    ▼
[إغلاق NCR]
    │
    ├─ يتم تلقائياً عند إكمال جميع المراحل
    ├─ total_delay_days = sum of all stage delay_days
    ├─ total_saved_days = sum of all stage saved_days
    │
    ▼
[التقارير والتصدير]
    ├─ قائمة التقارير مع فلترة (حسب الحالة/الأولوية/التاريخ)
    ├─ تقرير الاكتشافات (Discovery Report)
    ├─ تصدير PDF
    └─ تصدير Excel

```

---

## 4. هيكل URLs (Navigation Map)

```
/                                   →  redirect → dashboard أو login
/i18n/                              →  تغيير اللغة
/admin/                             →  Django Admin
/accounts/                          →  المصادقة
  ├─ login/                         →  تسجيل الدخول
  ├─ logout/                        →  تسجيل الخروج
  └─ profile/                       →  الملف الشخصي

/ncr/                               →  إدارة NCR
  ├─ /                              →  قائمة NCR (مع فلترة)
  ├─ create/                        →  إنشاء NCR جديد
  ├─ <id>/                          →  عرض تفاصيل NCR
  ├─ <id>/edit/                     →  تعديل NCR
  ├─ <id>/quality/                  →  تفاصيل الجودة والموافقات
  ├─ <ncr_id>/stage/<stage_id>/complete/  →  إكمال مرحلة
  ├─ export/                        →  تصدير Excel
  ├─ import/                        →  استيراد Excel
  └─ check-duplicate/               →  التحقق من تكرار رقم NCR

/dashboard/                         →  لوحة التحكم
  └─ /                              →  الرئيسية (إحصائيات, رسوم بيانية)

/reports/                           →  التقارير
  ├─ /                              →  قائمة التقارير
  ├─ discovery/                     →  تقرير الاكتشافات
  ├─ export/pdf/                    →  تصدير PDF
  └─ export/excel/                  →  تصدير Excel

/settings/                          →  الإعدادات (للمشرفين فقط)
  ├─ /                              →  لوحة الإعدادات
  ├─ stage/                         →  إدارة مراحل سير العمل
  ├─ user/                          →  إدارة المستخدمين
  ├─ ncr/                           →  إدارة NCR (تعديل/حذف)
  ├─ system/                        →  إعدادات النظام
  ├─ engineer/                      →  إدارة المهندسين
  ├─ priority/                      →  إدارة الأولويات
  ├─ group/                         →  إدارة المجموعات
  ├─ permissions/                   →  إدارة الصلاحيات
  ├─ backup/                        →  النسخ الاحتياطي
  ├─ restore/<filename>/            →  استعادة نسخة
  ├─ maintenance/toggle/            →  تفعيل/تعطيل وضع الصيانة
  ├─ system-logs/                   →  سجلات النظام
  ├─ sessions/clear/                →  مسح الجلسات
  ├─ database/optimize/             →  تحسين قاعدة البيانات
  └─ system-health/                 →  فحص صحة النظام

/api/                               →  REST API
  ├─ ncr/                           →  NCR API
  ├─ ncr-stages/                    →  مراحل NCR API
  └─ audit-logs/                    →  سجل التدقيق API
```

---

## 5. صلاحيات المستخدمين (Roles & Permissions)

### 5.1 أنواع الصلاحيات

```
┌──────────────────────────────────────────────────────┐
│                  صلاحيات المستخدم                      │
├──────────────────────────────────────────────────────┤
│                                                        │
│  1. صلاحيات الوحدات (Module Permissions):              │
│     ├─ DASHBOARD   →  لوحة التحكم                      │
│     ├─ NCR_LIST    →  قائمة NCR                       │
│     └─ REPORTS     →  التقارير                         │
│                                                        │
│  2. صلاحيات مراحل العمل (Stage Permissions):           │
│     ├─ can_view       →  عرض المرحلة                   │
│     ├─ can_complete   →  إكمال المرحلة                 │
│     └─ can_assign     →  تعيين مستخدم للمرحلة          │
│                                                        │
│  3. صلاحيات لوحة التحكم (Widget Permissions):          │
│     ├─ RECENT_NCRS, RECENT_ACTIVITY                    │
│     ├─ AUDIT_SUMMARY, STAGE_PERFORMANCE                │
│     ├─ DELAY_BY_STAGE, MONTHLY_TREND                   │
│     ├─ BY_STATUS, BY_PRIORITY, AVG_EFFICIENCY          │
│     ├─ DELAYED_STAGES, PRIORITY_CARDS, ACTIVE_NCRS     │
│                                                        │
│  4. صلاحيات الموافقة (Approval Permissions):           │
│     ├─ QUALITY_MANAGER   →  مدير الجودة                │
│     ├─ PROJECT_MANAGER   →  مدير المشروع               │
│     └─ DIRECT_MANAGER    →  مدير مباشر                 │
│                                                        │
│  5. صلاحيات المستخدم (User-level overrides):           │
│     ├─ can_approve_quality                             │
│     ├─ can_approve_project                             │
│     ├─ can_approve_direct                              │
│     └─ can_edit_quality_details                        │
│                                                        │
│  6. صلاحيات Django الافتراضية:                         │
│     ├─ ncr.view_ncr, ncr.add_ncr, ncr.change_ncr       │
│     └─ (تُستخدم في decorators)                         │
└──────────────────────────────────────────────────────┘
```

---

## 6. هيكل الخدمات (Services Layer)

```
services/
├── security.py
│   ├── IPBanManager           → إدارة حظر IP
│   ├── SecurityHeadersMiddleware → رؤوس الأمان HTTP
│   ├── IPBanMiddleware        → منع IP المحظور
│   ├── SessionSecurityMiddleware → أمان الجلسات
│   ├── SQLInjectionMiddleware  → حماية من SQL Injection
│   ├── DataValidationMiddleware → التحقق من حجم البيانات
│   ├── SecureFileUploadMiddleware → التحقق من الملفات
│   ├── RateLimiter            → تحديد معدل الطلبات
│   ├── InputSanitizer         → تنظيف المدخلات
│   ├── SecurityAudit          → تسجيل الأحداث الأمنية
│   └── SecurityCheckMixin     → فحص الأمان
│
├── security_config.py         → إعدادات الأمان
├── access_control.py          → التحكم في الوصول للوحدات
├── filters.py                 → فلترة NCR حسب الصلاحيات
├── calculations.py            → حسابات الأداء والكفاءة
├── error_handler.py           → معالجة الأخطاء
│   ├── AutoErrorHandler       → تسجيل وإخطار بالأخطاء
│   ├── ErrorReportingMiddleware
│   ├── custom_error_handler_* → صفحات الأخطاء
│   ├── DataValidator          → التحقق من صحة البيانات
│   └── auto_retry             → إعادة المحاولة تلقائياً
│
├── maintenance_middleware.py  → وضع الصيانة
├── session_timeout.py         → انتهاء الجلسة
├── locale_middleware.py       → اللغة العربية الافتراضية
├── env_manager.py             → إدارة المتغيرات البيئية
└── system_check.py            → فحص صحة النظام
```

---

## 7. مكونات لوحة التحكم (Dashboard)

```
┌──────────────────────────────────────────────────────────┐
│                    لوحة التحكم الرئيسية                    │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐  │
│  │OPEN  │ │ IN   │ │CLOSED│ │HIGH  │ │Delay │ │Saved │  │
│  │NCRs  │ │PROG  │ │NCRs  │ │Priority│ │Days  │ │Days  │  │
│  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘  │
│                                                          │
│  ┌──────────────────────┐  ┌──────────────────────────┐   │
│  │  NCR Status Chart    │  │  Priority Distribution  │   │
│  │  (Pie/Donut)         │  │  (Bar Chart)            │   │
│  └──────────────────────┘  └──────────────────────────┘   │
│                                                          │
│  ┌──────────────────────┐  ┌──────────────────────────┐   │
│  │  Monthly Trend       │  │  Stage Performance       │   │
│  │  (Line Chart)        │  │  (Bar/Radar)            │   │
│  └──────────────────────┘  └──────────────────────────┘   │
│                                                          │
│  ┌──────────────────────┐  ┌──────────────────────────┐   │
│  │  Recent NCRs         │  │  Recent Activity         │   │
│  │  (Table - last 5)    │  │  (Audit Log Feed)        │   │
│  └──────────────────────┘  └──────────────────────────┘   │
│                                                          │
│  ┌──────────────────────┐  ┌──────────────────────────┐   │
│  │  Efficiency Gauge    │  │  Delayed Stages          │   │
│  │  (Gauge Chart)       │  │  (Alert List)            │   │
│  └──────────────────────┘  └──────────────────────────┘   │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## 8. Deployment Instructions (النشر)

### 8.1 المتطلبات
```bash
Python 3.12+
Redis Server (لـ Celery - اختياري)
```

### 8.2 التثبيت
```bash
# 1. إنشاء وتفعيل البيئة الافتراضية
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# 2. تثبيت الحزم
pip install -r requirements.txt

# 3. إعداد قاعدة البيانات
python manage.py migrate
python manage.py createsuperuser

# 4. جمع الملفات الثابتة
python manage.py collectstatic --noinput

# 5. تشغيل الخادم
python manage.py runserver 0.0.0.0:8000
```

### 8.3 النشر على Render
```yaml
# render.yaml (موجود في المشروع)
services:
  - type: web
    name: ncr-system
    buildCommand: |
      pip install -r requirements.txt
      python manage.py collectstatic --noinput
      python manage.py migrate --noinput
    startCommand: gunicorn config.wsgi --bind 0.0.0.0:$PORT --workers 4
    envVars:
      - key: DEBUG
        value: "False"
      - key: SECRET_KEY
        generateValue: true
      - key: ALLOWED_HOSTS
        value: ".onrender.com,localhost"
```

### 8.4 متغيرات البيئة (.env)
```env
USE_SQLITE=true                 # استخدم SQLite
USE_SQLSERVER=false             # استخدم SQL Server
DEBUG=True                      # وضع التطوير
SECRET_KEY=your-secret-key      # مفتاح التشفير
ALLOWED_HOSTS=localhost,127.0.0.1
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# SQL Server (اختياري)
DB_ENGINE=mssql
DB_NAME=NCR_DB
DB_USER=sa
DB_PASSWORD=admin123
DB_HOST=localhost\SQLEXPRESS

# PostgreSQL (اختياري - Render)
DATABASE_URL=postgres://user:pass@host:5432/db
```

---

## 9. وحدات النظام Summary

| الوحدة | المسؤولية | الملفات |
|--------|------------|---------|
| `accounts` | المصادقة, المستخدمين, الأدوار | models.py, views.py, forms.py, urls.py |
| `ncr` | جوهر النظام - NCR, Engineer, جودة, تدقيق | models.py, views.py, urls.py, api_views.py, api_urls.py |
| `workflow` | مراحل العمل, الصلاحيات | models.py (لا يوجد views أو URLs) |
| `dashboard` | لوحة التحكم والإحصائيات | views.py, urls.py |
| `reports` | التقارير والتصدير (PDF/Excel) | views.py, urls.py |
| `settings` | إدارة النظام كامل (CRUD لكل شيء) | views.py, views_permissions.py, urls.py |
| `notifications` | الإشعارات (قيد التطوير) | views.py, urls.py (فارغة) |

---

## 10. المخطط الأمني

```
                     ┌─────────────────────────┐
                     │      HTTP Request        │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  1. SecurityMiddleware   │  (Django)
                     │  - HTTPS redirect       │
                     │  - HSTS headers         │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  2. MaintenanceMiddleware │
                     │  - منع غير المشرفين      │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  3. SessionMiddleware    │  (Django)
                     │  - إدارة الجلسات        │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  4. IPBanMiddleware      │
                     │  - حظر IP المحظورة      │
                     │  - يستثني /accounts/login │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  5. SecurityHeaders      │
                     │  - CSP, XSS, Frame, HSTS │
                     │  - فحص IP المحظور       │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  6. SessionSecurity      │
                     │  - التحقق من User-Agent  │
                     │  - التحقق من IP         │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  7. SQLInjection         │
                     │  - فحص المدخلات         │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  8. DataValidation       │
                     │  - فحص حجم البيانات     │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  9. CSRF Middleware      │  (Django)
                     │  - حماية من CSRF        │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  10. AuthMiddleware      │  (Django)
                     │  - ربط المستخدم        │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │  11. ErrorReporting      │
                     │  - تسجيل الأخطاء        │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │      View Function       │
                     │  (بعد التحقق من الصلاحيات)│
                     └─────────────────────────┘
```

---

## 11. الإصدارات والمكتبات (Requirements)

```
Django==5.0.7                     # Web Framework
gunicorn==23.0.0                  # WSGI Server (إنتاج)
whitenoise==6.9.0                 # Static Files (إنتاج)
dj-database-url==2.3.0            # قراءة DATABASE_URL
psycopg2-binary==2.9.12           # PostgreSQL
Pillow==12.2.0                    # معالجة الصور
django-crispy-forms==2.5          # نماذج Bootstrap
crispy-bootstrap5==2026.3         # Bootstrap 5 للـ crispy
django-filter==25.1               # فلترة النماذج
djangorestframework==3.17.1       # REST API
django-cors-headers==4.9.0        # CORS
python-decouple==3.8              # قراءة .env
openpyxl==3.1.5                   # Excel
xhtml2pdf==0.2.17                 # PDF
celery==5.6.3                     # مهام مجدولة
redis==7.4.0                      # Broker
qrcode==8.2                       # QR Code
arabic-reshaper==3.0.1            # تشكيل عربي
python-bidi==0.6.10               # Bidi عربي
reportlab==4.5.1                  # PDF عربي
pyHanko==0.35.1                   # توقيع إلكتروني
cryptography==48.0.0              # تشفير
requests==2.34.2                  # HTTP
sqlparse==0.5.5                   # SQL
mssql-django                      # SQL Server (اختياري)
pyodbc                            # SQL Server (اختياري)
```

---

## 12. قائمة مراجعة للنقل (Checklist)

| البند | الوصف |
|-------|-------|
| Python | نسخة 3.12+ |
| Database | SQLite / SQL Server / PostgreSQL |
| Redis | مطلوب لـ Celery (اختياري) |
| Node.js | مطلوب لـ mobile-desktop فقط |
| Environment | إنشاء `.env` من القالب |
| Secret Key | توليد مفتاح جديد للسيرفر الجديد |
| Static Files | تشغيل `collectstatic` |
| Media Files | نقل مجلد `media/` |
| Database | تشغيل `migrate` |
| Superuser | إنشاء مشرف جديد |
| Translations | ترجمة ملفات اللغة (`compilemessages`) |
| Firewall | فتح المنفذ 8000 |
| SSL | شهادة SSL للإنتاج |
| Backup | نسخ احتياطي للبيانات قبل النقل |

---

> تم توثيق النظام كاملاً - NCR Management System
> تاريخ التوثيق: يونيو 2026
