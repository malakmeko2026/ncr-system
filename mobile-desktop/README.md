# NCR - Mobile & Desktop Deployment

## 1. PWA (Progressive Web App) — يعمل فوراً

**PWA مضاف بالفعل.** افتح التطبيق في Chrome أو Edge:

- **Android:** سيظهر إشعار "أضف إلى الشاشة الرئيسية"
- **iPhone Safari:** اضغط زر المشاركة → "أضف إلى الشاشة الرئيسية"
- **Windows/Mac:** يظهر أيقونة تثبيت في شريط العنوان

بدون أي تثبيت إضافي. التعديلات في Django تنعكس تلقائياً.

---

## 2. Android APK (عبر Capacitor)

### المتطلبات:
1. **Node.js** (https://nodejs.org) — اختر LTS
2. **Java 17+** (https://adoptium.net)
3. **Android Studio** (https://developer.android.com/studio)

### التشغيل:

```powershell
# 1. شغل السيرفر
cd ncr_system
venv\Scripts\python manage.py runserver 0.0.0.0:8000

# 2. في terminal جديد:
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android

# 3. أضف Android platform
npx cap init NCRManagement com.ncr.management --webDir static
npx cap add android

# 4. افتح Android Studio
npx cap open android

# 5. في Android Studio: Build → Build Bundle(s) / APK → Build APK
#    APK会在 android\app\build\outputs\apk\debug\
```

### للإصدار النهائي:
```powershell
# غير server.url في capacitor.config.json إلى رابط السيرفر الفعلي
# ثم:
npx cap sync
npx cap open android  # → Build → Generate Signed Bundle / APK
```

---

## 3. Desktop App (عبر Tauri)

### المتطلبات:
1. **Node.js** (https://nodejs.org)
2. **Rust** (https://rustup.rs)

### التشغيل:

```powershell
# 1. شغل السيرفر
venv\Scripts\python manage.py runserver 0.0.0.0:8000

# 2. في terminal جديد:
npm install -g @tauri-apps/cli

# 3. للتجربة (يشتغل مع السيرفر مباشرة):
npx tauri dev

# 4. للبناء النهائي (ينتج exe/msi):
npx tauri build
```

الملف التنفيذي سيكون في `src-tauri\target\release\`.

---

## ملاحظات مهمة

- **السيرفر:** أي تطبيق (PWA/Android/Desktop) يحتاج السيرفر شغال. للإنتاج، انشر Django على خادم (PythonAnywhere, Railway, DigitalOcean).
- **التحديثات:** PWA و Capacitor يعرضان HTML من السيرفر — أي تعديل في كود Django يظهر فوراً بدون تحديث المتجر.
- **Tauri:** يبني نسخة ثابتة، لذلك يحتاج `tauri build` بعد كل تعديل.
