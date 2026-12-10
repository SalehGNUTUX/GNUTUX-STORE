<div align="center">

<img src="docs/assets/logo.png" width="96" alt="">

# متجر GNUTUX · GNUTUX Store

**[افتح المتجر](https://salehgnutux.github.io/GNUTUX-STORE/) · [Open the store](https://salehgnutux.github.io/GNUTUX-STORE/en/)**

[English below](#english)

</div>

<div dir="rtl">

متجر تطبيقات يُبنى تلقائياً من مشاريع حساب واحد على GitHub: برامج لينكس، وتطبيقات أندرويد، وتطبيقات الويب، وأدوات الطرفية. يعرض كل مشاريع GNUTUX، ويمكن لأي مطوّر تضمينه في مشروعه، أو صنع متجر لحسابه هو بتغيير ملف واحد.

## ما يفعله

- **يتحدث وحده.** عند فتح المتجر يُسأل GitHub مباشرة، فيظهر المشروع الجديد والإصدار الجديد فور نشره، دون رمز وصول ودون إعداد. ويُعاد بناء الصفحات دورياً لجلب الأيقونات ولقطات الشاشة.
- **يكتشف التفاصيل بنفسه:** نوع التطبيق من ملفات الإصدار، والأيقونة، واللقطات، والقسم، ونسخة الويب، وبصمات SHA-256.
- **يقترح الحزمة المناسبة** لتوزيعة الزائر ومعالجه، ورمز QR لتطبيقات الهاتف.
- **له تطبيق سطح مكتب** يثبّت البرامج ويحدّثها ويزيلها دون صلاحيات المدير، بعد التحقق من بصمة الملف. وهو متجر نظام [GNUTUX OS](https://salehgnutux.github.io/GNUTUX-OS/).

## تطبيق سطح المكتب على أي توزيعة

</div>

```sh
curl -fsSL https://raw.githubusercontent.com/SalehGNUTUX/GNUTUX-STORE/main/app/install.sh | sh
```

<div dir="rtl">

يحتاج Python 3 وGTK 4 وlibadwaita. للإزالة: `sh app/install.sh --remove`.

## تضمين المتجر في موقعك

سطر واحد في المكان الذي تريد ظهوره فيه (`data-lang` تقبل `ar` أو `en`):

</div>

```html
<script src="https://salehgnutux.github.io/GNUTUX-STORE/embed.js" data-lang="ar" async></script>
```

<div dir="rtl">

ولاستعمال البيانات وحدها، القائمة كلها في ملف JSON واحد: `https://salehgnutux.github.io/GNUTUX-STORE/catalog.json`

## متجر لحسابك أنت

1. انسخ المستودع (Fork) أو استعمله قالباً.
2. في `store.json` غيّر `owner` إلى اسم حسابك، ثم العنوان والوصف والروابط. وأفرغ `overrides.json` ليبقى فيه `{}`.
3. ضع شعارك في `docs/assets/logo.png` و`favicon.png`.
4. فعّل GitHub Pages من الإعدادات: الفرع `main` والمجلد `/docs`.
5. شغّل `update-store` من تبويب Actions، أو محلياً: `python3 tools/build.py` (يحتاج Pillow، وsegno لرموز QR).

لتطبيق سطح المكتب ضع في `/etc/gnutux-store.json`: ‏`{"site": "https://you.github.io/STORE/", "owner": "you"}`. ولا ينزّل التطبيق إلا من إصدارات هذا الحساب.

لتوليد المتجر داخل موقع قائم بتصميمه هو: `python3 tools/build.py render --config path/to/store.json` (انظر `tools/store.json` في مستودع GNUTUX OS مثالاً).

## التحكم في مشروع بعينه

- الوسم (topic) ‏`gnutux-hide` يخفي المستودع، و`gnutux-store` يُظهر نسخة متفرعة (fork).
- ملف `gnutux.json` في المشروع، أو مدخل في `overrides.json`، يحدد ما لم يُكتشف جيداً: `name` و`desc` (`ar` و`en`)، و`category`، و`platforms`، و`web`، و`icon`، و`screenshots`، و`hide`.

الرخصة GPL-3.0، والرموز من Font Awesome Free (‏CC BY 4.0).

</div>

---

## English

An app store built automatically from one GitHub account's projects: Linux apps, Android apps, web apps and terminal tools. It lists every GNUTUX project, and any developer can put it in their own site or make a store for their own account by changing one file.

- **Updates itself.** When the store is opened it asks GitHub directly, so a new project or release shows as soon as it is published, with no token and no setup. The pages are rebuilt from time to time for icons and screenshots. (GitHub allows 60 such requests an hour per address; beyond that the last built list is shown.)
- **Finds the details itself:** kind of app from the release files, icon, screenshots, category, web version, SHA-256 checksums.
- **Suggests the right package** for the visitor's distribution and processor, with a QR code for phone apps.
- **Desktop app** that installs, updates and removes apps without administrator rights, after checking each file's checksum. It is the store of [GNUTUX OS](https://salehgnutux.github.io/GNUTUX-OS/en/).

**Desktop app on any distribution** (Python 3, GTK 4, libadwaita):

```sh
curl -fsSL https://raw.githubusercontent.com/SalehGNUTUX/GNUTUX-STORE/main/app/install.sh | sh
```

**In your site:**

```html
<script src="https://salehgnutux.github.io/GNUTUX-STORE/embed.js" data-lang="en" async></script>
```

The data alone: `https://salehgnutux.github.io/GNUTUX-STORE/catalog.json`

**A store for your own account:** fork this repository, set `owner`, titles and links in `store.json`, empty `overrides.json` to `{}`, replace `docs/assets/logo.png` and `favicon.png`, turn on GitHub Pages (`main`, `/docs`), then run the `update-store` workflow or `python3 tools/build.py` (Pillow; segno for QR codes). For the desktop app write `/etc/gnutux-store.json`: `{"site": "https://you.github.io/STORE/", "owner": "you"}`; it downloads only from that account's releases. To render the store inside an existing site with that site's look: `python3 tools/build.py render --config path/to/store.json`.

**Per project:** the topic `gnutux-hide` hides a repository and `gnutux-store` lists a fork; a `gnutux.json` file in the project, or an entry in `overrides.json`, sets `name`, `desc` (`ar`, `en`), `category`, `platforms`, `web`, `icon`, `screenshots` or `hide`.

| Path | |
|---|---|
| `store.json`, `overrides.json` | what is particular to this store |
| `tools/build.py` | reads GitHub, writes `docs/` |
| `web/` | style and script of the pages |
| `app/` | desktop app (Python, GTK 4) |
| `docs/` | the published store (generated), and `embed.js` |

License: GPL-3.0. Icons: Font Awesome Free (CC BY 4.0).
