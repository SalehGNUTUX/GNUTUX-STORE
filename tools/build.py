#!/usr/bin/env python3
"""GNUTUX Store: an app store made from a developer's GitHub projects.

    python3 tools/build.py                    # fetch from GitHub, then render
    python3 tools/build.py fetch              # catalog.json + media/ (icons, screenshots)
    python3 tools/build.py render             # the web pages
    python3 tools/build.py render --config ../my-site/store.json

Everything that is particular to one store (the GitHub account, titles, links,
where the files go) is in store.json, next to this folder; --config names
another one, whose paths are relative to it. See README.md.

Fetch needs Pillow and, only for GitHub's higher request limit, a token
(GH_TOKEN, GITHUB_TOKEN or `gh auth token`); segno (optional) adds a QR code
for Android downloads. The pages need no token: they ask GitHub's public API
for new projects and releases in the visitor's browser (web/store.js).

Which projects are listed:
  - public repositories of the owner only: a repository that is deleted or
    made private disappears at the next update, with its pictures;
  - archived repositories, and those with the topic "gnutux-hide", are hidden;
  - a fork is listed only when it carries commits of the owner (or has the
    topic "gnutux-store"): untouched forks stay out.
Details are detected (kind of app from the release files, icon, screenshots,
category, and the web version: a Pages folder with its own index.html and
web-app manifest); overrides.json, then a gnutux.json file in the repository
(the project's own, so the freshest), win over what is detected.
"""
from pathlib import Path
import datetime
import html
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "web"
CONFIG = HERE.parent / "store.json"
if "--config" in sys.argv:
    k = sys.argv.index("--config")
    CONFIG = Path(sys.argv[k + 1]).resolve()
    del sys.argv[k:k + 2]
CFG = json.loads(CONFIG.read_text(encoding="utf-8"))
ROOT = CONFIG.parent
OWNER = CFG["owner"]
OUT = ROOT / CFG.get("catalog", "docs")          # catalog.json and media/
ASSETS = ROOT / CFG.get("assets", "docs/assets")  # style sheets, script, logo
MEDIA = OUT / "media"
CATALOG = OUT / "catalog.json"
OVERRIDES = ROOT / CFG.get("overrides", "overrides.json")

CATEGORIES = [  # order of the sections on the page
    ("islamic", "إسلاميات وقرآن", "Islamic & Quran"),
    ("education", "تعليم وأطفال", "Learning & kids"),
    ("media", "وسائط وتنزيل", "Media & downloads"),
    ("productivity", "إنتاجية وأعمال", "Productivity & business"),
    ("internet", "إنترنت ومواقع", "Internet & websites"),
    ("network", "شبكات", "Networking"),
    ("system", "أدوات النظام", "System tools"),
    ("utilities", "أدوات متنوعة", "Utilities"),
]
KEYWORDS = [  # fallback for new projects without a category
    ("islamic", r"quran|qur'an|salat|prayer|muslim|islam|hisn|zakat|dhikr|dikr|adhkar|قرآن|القرآن|صلاة|إسلام|مسلم|زكاة|ذكر|أذكار"),
    ("education", r"kids|child|learn|educat|school|أطفال|الطفل|تعليم"),
    ("media", r"media|download|video|audio|radio|music|convert|وسائط|تنزيل|فيديو|صوت|إذاع"),
    ("network", r"network|wifi|bluetooth|\bip\b|شبكة|الشبكة"),
    ("system", r"system|grub|package|terminal|disk|usb|boot|kernel|نظام|الطرفية|حزم|أقراص"),
    ("productivity", r"markdown|editor|pos\b|finance|invoice|notes|محرر|مالية|بيع"),
    ("internet", r"social|blog|news|site|web|fediverse|مدونة|موقع|أخبار|تواصل"),
]
PLATFORMS = [  # id, Arabic, English
    ("desktop", "لينكس", "Linux"),
    ("android", "أندرويد", "Android"),
    ("web", "ويب", "Web"),
    ("cli", "الطرفية", "Terminal"),
]
ASSET_KINDS = [  # suffix, kind, platform
    (".apk", "apk", "android"), (".appimage", "appimage", "desktop"), (".deb", "deb", "desktop"),
    (".rpm", "rpm", "desktop"), (".flatpak", "flatpak", "desktop"), (".flatpakref", "flatpak", "desktop"),
    (".snap", "snap", "desktop"), (".exe", "windows", None), (".msi", "windows", None), (".dmg", "mac", None),
]
IMG = re.compile(r"\.(png|webp|jpe?g|svg)$", re.I)
SKIP = re.compile(r"(^|/)(node_modules|vendor|\.git|tests?|third[-_]party|dist-electron|\.github)/", re.I)
SHOTS = re.compile(r"(^|/)(screenshots?|phonescreenshots|teninchscreenshots|seveninchscreenshots|screens|captures|لقطات[^/]*)/", re.I)


# --------------------------------------------------------------------- GitHub
def token():
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not t and shutil.which("gh"):
        t = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    if not t:
        print("no GitHub token: GitHub allows 60 requests an hour without one, enough for a few projects only")
    return t


TOKEN = None


def get(url, raw=False):
    if not url.startswith("http"):
        url = "https://api.github.com/" + url
    req = urllib.request.Request(url, headers={"User-Agent": "gnutux-store"})
    if "api.github.com" in url:
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if TOKEN:
            req.add_header("Authorization", f"Bearer {TOKEN}")
    for left in (3, 2, 1, 0):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body, link = r.read(), r.headers.get("Link", "")
            break
        except (http.client.HTTPException, ConnectionError, TimeoutError):  # a cut connection: again
            if not left:
                raise urllib.error.URLError("the connection was cut four times") from None
            time.sleep(3)
    return body if raw else (json.loads(body), link)


def api(path):
    return get(path)[0]


def api_all(path):
    out, url = [], path
    while url:
        data, link = get(url)
        out += data
        m = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = m.group(1) if m else None
    return out


MANIFESTS = ("manifest.json", "manifest.webmanifest", "site.webmanifest")
WORKERS = ("sw.js", "service-worker.js")


def web_app_url(files, pages):
    """The web version of a project whose site is a presentation page.

    Every folder of the Pages site (the branch root, or docs/) that holds a
    runnable web app is a candidate: its own index.html next to a web-app
    manifest or a service worker (source folders such as src/, public/ and
    node_modules/ are left out). The project page decides among them: a
    candidate it links to wins; among several, the newest version
    (GT-MARKDAWIN-v3.0 over v2.0) and the built copy (dist/). Without such a
    link, a folder named web, app or pwa, then the newest version."""
    if not pages:
        return ""
    apps = set()
    for prefix in ("", "docs/"):
        for p in files:
            if not p.startswith(prefix) or not p.endswith("/index.html"):
                continue
            d = p[len(prefix):-len("/index.html")]
            if not d or re.search(r"(^|/)(src|public|node_modules|assets)(/|$)", d):
                continue
            if any(f"{prefix}{d}/{m}" in files for m in MANIFESTS + WORKERS):
                apps.add(d)
    if not apps:
        return ""

    def rank(d):
        version = tuple(int(n) for n in re.findall(r"\d+", d))
        return (version, d.endswith("dist") or "/dist" in d)

    try:
        front = get(pages, raw=True).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError):
        front = ""
    linked = set()
    for href in re.findall(r"""href=["']([^"'#?]+)""", front):
        url = urllib.parse.urljoin(pages, href.strip())
        if not url.startswith(pages):
            continue
        d = url[len(pages):]
        d = re.sub(r"(^|/)index\.html?$", "", d).strip("/")
        if d in apps:
            linked.add(d)
    if linked:
        return pages + max(linked, key=rank) + "/"
    named = [d for d in apps if d.split("/")[0].lower() in ("web", "app", "pwa")]
    return pages + max(named or apps, key=rank) + "/"


def split_bilingual(text):
    """'Arabic text / English text' -> (ar, en); otherwise (text, text)."""
    parts = [s.strip() for s in text.split(" / ")]
    if len(parts) == 2 and re.search(r"[\u0600-\u06FF]", parts[0]) and not re.search(r"[\u0600-\u06FF]", parts[1]):
        return parts[0], parts[1]
    return text.strip(), text.strip()


def raw_file(repo, ref, path):
    q = urllib.parse.quote(path)
    return get(f"https://raw.githubusercontent.com/{OWNER}/{repo}/{ref}/{q}", raw=True)


def fork_is_ours(r):
    """A fork counts as ours only when it carries the owner's commits."""
    if "gnutux-store" in r.get("topics", []):
        return True
    full = api(f"repos/{OWNER}/{r['name']}")
    parent = full.get("parent") or {}
    try:
        cmp = api(f"repos/{parent['full_name']}/compare/{parent['default_branch']}..."
                  f"{OWNER}:{r['default_branch']}")
        return cmp.get("ahead_by", 0) > 0
    except (urllib.error.HTTPError, KeyError):
        # no common history (re-uploaded fork): any commit by the owner?
        try:
            return bool(api(f"repos/{OWNER}/{r['name']}/commits?author={OWNER}&per_page=1"))
        except urllib.error.HTTPError:
            return False


# ------------------------------------------------------------------ detection
def declared_icon(files, repo, site):
    """The icon the project itself names on its own site: the largest icon of
    its web-app manifest, else apple-touch-icon, else <link rel="icon"> (not a
    .ico). It is what the author chose, so it beats any guess from file names
    (GT-NEWSTECH has an older, simpler SVG next to its real PNG logo). The URL
    is mapped back to the file in the repository (site root, docs/ or public/);
    None when the site names nothing found there."""
    if not site:
        return None
    try:
        page = get(site, raw=True).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError):
        return None

    def to_path(url):
        path = urllib.parse.urlparse(urllib.parse.urljoin(site, url)).path
        path = urllib.parse.unquote(path).lstrip("/")
        if path.lower().startswith(repo.lower() + "/"):
            path = path[len(repo) + 1:]
        for p in (path, "docs/" + path, "public/" + path):
            if p in files and IMG.search(p) and not p.lower().endswith(".ico"):
                return p
        return None

    def size_of(sizes):
        nums = [int(n) for n in re.findall(r"(\d+)x\d+", sizes or "")]
        return max(nums) if nums else 0

    links = []  # (rank, size, href)
    for tag in re.findall(r"<link\b[^>]*>", page, re.I):
        rel = (re.search(r"""rel=["']([^"']+)""", tag, re.I) or [None, ""])[1].lower()
        href = (re.search(r"""href=["']([^"']+)""", tag, re.I) or [None, ""])[1]
        if not href:
            continue
        if "manifest" in rel:
            try:
                man_url = urllib.parse.urljoin(site, href)
                man = json.loads(get(man_url, raw=True))
                for ic in man.get("icons", []):
                    if "monochrome" not in (ic.get("purpose") or ""):
                        links.append((3, size_of(ic.get("sizes")), urllib.parse.urljoin(man_url, ic.get("src", ""))))
            except (urllib.error.URLError, OSError, ValueError, AttributeError):
                pass
        elif "apple-touch-icon" in rel:
            links.append((2, size_of(re.search(r"""sizes=["']([^"']+)""", tag, re.I) and
                                     re.search(r"""sizes=["']([^"']+)""", tag, re.I)[1]), href))
        elif re.search(r"(^|\s)icon(\s|$)", rel):
            links.append((1, size_of(re.search(r"""sizes=["']([^"']+)""", tag, re.I) and
                                     re.search(r"""sizes=["']([^"']+)""", tag, re.I)[1]), href))
    for _rank, _size, href in sorted(links, reverse=True):
        p = to_path(href)
        if p:
            return p
    return None


def pick_icon(files, repo):
    best, best_score = None, -999
    own = re.sub(r"[^a-z0-9]", "", repo.lower())
    for p, size in files.items():
        if SKIP.search(p) or not IMG.search(p) or size > 5_000_000 or SHOTS.search(p):
            continue
        base = p.rsplit("/", 1)[-1].lower()
        stem = re.sub(r"[^a-z0-9]", "", base.rsplit(".", 1)[0])
        score = None
        if re.match(r"(logo|icon|app[-_]?icon|appicon)([-_.@]|$)", base):
            score = 50
        elif re.search(r"(icon|logo)", base) or (own and stem.startswith(own)):
            score = 45  # gmd-icon.png, gt-zakat-logo.png, gt-stacer.png
        if re.search(r"/hicolor/(256x256|512x512|scalable)/apps/", p) and score is None:
            score = 45
        if score is not None and "gui" in base:
            score += 3
        if re.search(r"fastlane/metadata/android/[^/]+/images/icon\.", p):
            score = 85
        if re.search(r"mipmap-xxxhdpi/ic_launcher(_round)?\.(png|webp)$", p):
            score = 70
        if score is None:
            continue
        if re.search(r"(512|256|192)", p):
            score += 12
        if re.search(r"(^|[^0-9])(16|22|24|32|48|64)(x|px|\.|$)", base):
            score -= 30
        if "favicon" in base or "tray" in base or "mono" in base:
            score -= 25
        if base.endswith(".svg"):
            score += 6
        score -= 3 * p.count("/")
        if score > best_score:
            best, best_score = p, score
    return best


def pick_shots(files, limit=4):
    cands = []
    for p, size in files.items():
        if SKIP.search(p) or not IMG.search(p) or p.lower().endswith(".svg") or size > 8_000_000:
            continue
        base = p.rsplit("/", 1)[-1].lower()
        top = p.count("/") <= 1 and re.match(r"(screenshot|preview|demo)[^/]*$", base)
        if SHOTS.search(p) or top:
            # Android store screenshots: one language only, English first
            order = (0 if "/en-us/" in p.lower() else 1 if "fastlane" not in p else 2, p)
            cands.append(order)
    seen_lang = None
    out = []
    for _, p in sorted(cands):
        m = re.search(r"fastlane/metadata/android/([^/]+)/", p)
        if m:
            seen_lang = seen_lang or m.group(1)
            if m.group(1) != seen_lang:
                continue
        out.append(p)
        if len(out) == limit:
            break
    return out


def category_of(r, text):
    for cat, rx in KEYWORDS:
        if re.search(rx, text, re.I):
            return cat
    return "utilities"


def newest_releases(name):
    """The releases, the one published last first. GitHub lists them by the date
    of their commit, so its first one is not always the newest. (web/store.js
    and app/gnutux-store choose the same way, all_assets() included.)"""
    try:
        rels = [r for r in api(f"repos/{OWNER}/{name}/releases?per_page=20") if not r.get("draft")]
    except urllib.error.HTTPError:
        return []
    return sorted(rels, key=lambda r: r.get("published_at") or "", reverse=True)


def all_assets(rels):
    """The files of the newest release. Some projects release their desktop and
    Android versions separately: a platform the newest release lacks comes from
    the newest earlier one that has it, and those files say their own version."""
    out = release_assets(rels[0]) if rels else []
    for plat in ("desktop", "android"):
        for rel in rels[1:]:
            if any(a["platform"] == plat for a in out):
                break
            if any(p == plat and a["name"].lower().endswith(suf)
                   for a in rel.get("assets", []) for suf, _k, p in ASSET_KINDS):
                out += [{**a, "version": rel["tag_name"]} for a in release_assets(rel) if a["platform"] == plat]
    return out


def release_assets(rel):
    sums = {}
    for a in rel.get("assets", []):
        n = a["name"].lower()
        if (n.endswith(".sha256") or "sha256sum" in n) and a["size"] < 100_000:
            try:
                txt = get(a["browser_download_url"], raw=True).decode("utf-8", "replace")
                for line in txt.splitlines():
                    m = re.match(r"([0-9a-f]{64})\s+\*?(\S+)", line.strip())
                    if m:
                        sums[Path(m.group(2)).name] = m.group(1)
            except (urllib.error.URLError, OSError):
                pass
    out = []
    for a in rel.get("assets", []):
        n = a["name"].lower()
        for suf, kind, plat in ASSET_KINDS:
            if n.endswith(suf):
                digest = (a.get("digest") or "").removeprefix("sha256:") or sums.get(a["name"], "")
                out.append({"kind": kind, "platform": plat, "name": a["name"], "url": a["browser_download_url"],
                            "size": a["size"], "sha256": digest})
                break
    # debug/unsigned test builds only when there is nothing else of that kind
    def test_build(n):
        return bool(re.search(r"debug|unsigned", n, re.I))
    out = [a for a in out if not test_build(a["name"])
           or not any(b["kind"] == a["kind"] and not test_build(b["name"]) for b in out)]
    for a in out:
        m = re.search(r"(arm64-v8a|armeabi-v7a|aarch64|arm64|armv7l|armv7|armhf|x86_64|amd64|i386|x86|universal)", a["name"], re.I)
        a["arch"] = m.group(1) if m else ""
    return out


# --------------------------------------------------------------------- images
def save_image(data, src, dest_stem, max_w, max_h):
    """Store a picture as WebP (SVG kept as is); returns the file name."""
    if src.lower().endswith(".svg"):
        if len(data) > 300_000 or b"<script" in data.lower():
            return None
        name = dest_stem.name + ".svg"
        (dest_stem.parent / name).write_bytes(data)
        return name
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.load()
    im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") or "transparency" in im.info else im.convert("RGB")
    im.thumbnail((max_w, max_h), Image.LANCZOS)
    name = dest_stem.name + ".webp"
    im.save(dest_stem.parent / name, "WEBP", quality=80, method=6)
    return name


def qr_svg(url, dest):
    try:
        import segno
    except ImportError:
        return None
    segno.make(url, error="m").save(str(dest), kind="svg", scale=6, border=2, dark="#120E05", light="#F1E9D2")
    return dest.name


# ---------------------------------------------------------------------- fetch
def fetch():
    global TOKEN
    TOKEN = token()
    old = {}
    if CATALOG.exists():
        old = {a["id"]: a for a in json.loads(CATALOG.read_text(encoding="utf-8"))["apps"]}
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.exists() else {}
    repos = api_all(f"users/{OWNER}/repos?per_page=100&type=owner")
    apps, skipped = [], []  # skipped: public projects left out, so the pages do not show them as new
    for r in sorted(repos, key=lambda r: r["name"].lower()):
        name = r["name"]
        if r.get("private") or r.get("archived") or "gnutux-hide" in r.get("topics", []):
            continue
        if r.get("fork") and not fork_is_ours(r):
            skipped.append(name)
            continue
        ref = r["default_branch"]
        try:
            tree = api(f"repos/{OWNER}/{name}/git/trees/{ref}?recursive=1").get("tree", [])
        except urllib.error.HTTPError:  # empty repository
            skipped.append(name)
            continue
        files = {t["path"]: t.get("size", 0) for t in tree if t["type"] == "blob"}
        blob = {t["path"]: t["sha"] for t in tree if t["type"] == "blob"}
        manifest = {}
        if "gnutux.json" in files:
            try:
                manifest = json.loads(raw_file(name, ref, "gnutux.json"))
            except (ValueError, urllib.error.URLError):
                print(f"  {name}: gnutux.json is not valid JSON, ignored")
        # the project's own gnutux.json is the freshest, so it wins over the overrides file
        ov = {**overrides.get(name, {}), **manifest}
        if ov.get("hide"):
            skipped.append(name)
            continue
        print("==>", name)

        rels = newest_releases(name)
        rel = rels[0] if rels else None
        assets = all_assets(rels)
        kinds = {a["kind"] for a in assets}
        pages = f"https://{OWNER.lower()}.github.io/{name}/" if r.get("has_pages") else ""
        home = (r.get("homepage") or "").strip()
        home = home if home.startswith("https://") else ""
        pwa = any(re.fullmatch(r"(public/|src/|app/)?(manifest\.json|manifest\.webmanifest|site\.webmanifest)", p)
                  for p in files) and any(re.search(r"(^|/)(sw|service-worker)\.js$", p) for p in files)
        android = "apk" in kinds or any(p.endswith("AndroidManifest.xml") for p in files) \
            or any(p.startswith("fastlane/metadata/android/") for p in files)
        desktop = bool(kinds & {"appimage", "deb", "rpm", "flatpak", "snap"})
        cli = r.get("language") == "Shell" and not desktop and not android
        app_url = web_app_url(files, home or pages) if not pwa else ""
        web_url = ov.get("web") or app_url or home or pages
        web = bool(web_url) and (pwa or bool(ov.get("web") or app_url) or not (desktop or android or cli))
        plats = ov.get("platforms") or [p for p, on in
                                         (("desktop", desktop), ("android", android), ("web", web), ("cli", cli)) if on]
        text = " ".join([name, r.get("description") or "", " ".join(r.get("topics", []))])

        # pictures: download only what changed since the last run
        d = MEDIA / name.lower()
        d.mkdir(parents=True, exist_ok=True)
        prev = old.get(name, {})
        keep = set()
        icon_src = ov.get("icon") or declared_icon(files, name, pages) or pick_icon(files, name)
        icon = None
        if icon_src and icon_src in blob:
            if prev.get("icon_src") == [icon_src, blob[icon_src]] and prev.get("icon") and (OUT / prev["icon"]).exists():
                icon = prev["icon"]
            else:
                try:
                    f = save_image(raw_file(name, ref, icon_src), icon_src, d / "icon", 192, 192)
                    icon = f"media/{name.lower()}/{f}" if f else None
                except Exception as ex:  # noqa: BLE001 - a broken picture must not stop the store
                    print(f"  icon {icon_src}: {ex}")
        if icon:
            keep.add(Path(icon).name)
        shot_srcs = ov.get("screenshots") or pick_shots(files)
        shots, shot_src = [], []
        prev_map = dict(zip([tuple(s) for s in prev.get("shot_src", [])], prev.get("shots", [])))
        for i, sp in enumerate(s for s in shot_srcs if s in blob):
            key = (sp, blob[sp])
            if key in prev_map and (OUT / prev_map[key]).exists():
                shots.append(prev_map[key])
            else:
                try:
                    f = save_image(raw_file(name, ref, sp), sp, d / f"shot{i + 1}", 1100, 900)
                except Exception as ex:  # noqa: BLE001
                    print(f"  shot {sp}: {ex}")
                    continue
                if not f:
                    continue
                shots.append(f"media/{name.lower()}/{f}")
            shot_src.append(list(key))
            keep.add(Path(shots[-1]).name)
        apk = next((a for a in assets if a["kind"] == "apk"), None)
        qr = None
        if apk:
            q = qr_svg(apk["url"], d / "qr.svg")
            if q:
                qr = f"media/{name.lower()}/{q}"
                keep.add(q)
        for f in d.iterdir():  # pictures no longer used
            if f.name not in keep:
                f.unlink()

        desc_ar, desc_en = split_bilingual(r.get("description") or "")
        apps.append({
            "id": name,
            "name": {"ar": ov.get("name", {}).get("ar") or name, "en": ov.get("name", {}).get("en") or name},
            "desc": {"ar": ov.get("desc", {}).get("ar") or desc_ar, "en": ov.get("desc", {}).get("en") or desc_en},
            "category": ov.get("category") or category_of(r, text),
            "platforms": plats,
            "repo": r["html_url"],
            "web": web_url if "web" in plats else "",
            "page": (home or pages) if (home or pages) != web_url or "web" not in plats else "",
            "icon": icon, "icon_src": [icon_src, blob[icon_src]] if icon else None,
            "shots": shots, "shot_src": shot_src,
            "qr": qr,
            "version": (rel or {}).get("tag_name", ""),
            "released": ((rel or {}).get("published_at") or "")[:10],
            "updated": (r.get("pushed_at") or "")[:10],
            "pushed": r.get("pushed_at") or "",
            "license": (r.get("license") or {}).get("spdx_id") or "",
            "language": r.get("language") or "",
            "stars": r.get("stargazers_count", 0),
            "fork": bool(r.get("fork")),
            "assets": assets,
        })

    # projects gone from GitHub (deleted, private, hidden): drop their pictures
    ids = {a["id"].lower() for a in apps}
    if MEDIA.exists():
        for d in MEDIA.iterdir():
            if d.is_dir() and d.name not in ids:
                print("  removed:", d.name)
                shutil.rmtree(d)
    apps.sort(key=lambda a: a["updated"], reverse=True)
    data = {"owner": OWNER, "apps": apps, "skipped": sorted(skipped),
            "rules": {"kinds": ASSET_KINDS, "keywords": KEYWORDS}}  # for the desktop app's own check
    # keep the old date when nothing changed, so the file (and git) stay quiet
    oldfull = json.loads(CATALOG.read_text(encoding="utf-8")) if CATALOG.exists() else {}

    def visible(d):  # what a visitor can see: not the exact time of the last push
        return {"owner": d.get("owner"), "skipped": d.get("skipped"), "rules": json.loads(json.dumps(d.get("rules"))),
                "apps": sorted(({k: v for k, v in a.items() if k != "pushed"} for a in d.get("apps", [])),
                               key=lambda a: a["id"])}
    if visible(oldfull) == visible(data):
        print(f"catalog: {len(apps)} apps, nothing new")
        return
    data = {"generated":
            datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), **data}
    OUT.mkdir(parents=True, exist_ok=True)
    CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"catalog: {len(apps)} apps")


# --------------------------------------------------------------------- render
LATEST = 8  # releases in the "Latest releases" list
NEW_DAYS = 14  # a release this recent gets the "New" label (web/store.js)

T = {
    "ar": {"dir": "rtl", "lang_name": "العربية",
           "search": "ابحث عن تطبيق…", "all": "الكل", "apps": "تطبيقاً", "empty": "لا يوجد تطبيق يطابق بحثك.",
           "download": "تنزيل", "open": "افتح", "source": "الشيفرة المصدرية", "page": "صفحة المشروع",
           "version": "الإصدار", "updated": "آخر تحديث", "license": "الرخصة", "close": "إغلاق",
           "scan": "امسح الرمز بهاتفك لتنزيل التطبيق", "sha": "بصمات SHA-256 للتحقق من الملفات", "copy": "نسخ", "copied": "نُسخ ✓",
           "cli_hint": "أداة طرفية: تعليمات التثبيت في صفحة المشروع على GitHub.",
           "gen": "حُدّثت القائمة تلقائياً من GitHub في", "live": "فُحص الجديد مباشرة من GitHub الساعة", "new": "جديد", "latest": "أحدث الإصدارات", "fork": "نسخة معدّلة من مشروع آخر",
           "kinds": {"apk": "APK", "appimage": "AppImage", "deb": "DEB", "rpm": "RPM", "flatpak": "Flatpak",
                     "snap": "Snap", "windows": "ويندوز", "mac": "ماك"},
           "sys": "نظامك:", "fams": {"deb": "ديبيان / أوبونتو / مينت", "rpm": "فيدورا / أوبن سوزي",
                                     "atomic": "GNUTUX OS / نظام ذرّي", "other": "توزيعة أخرى"},
           "best": "الأنسب لنظامك"},
    "en": {"dir": "ltr", "lang_name": "English",
           "search": "Search apps…", "all": "All", "apps": "apps", "empty": "No app matches your search.",
           "download": "Download", "open": "Open", "source": "Source code", "page": "Project page",
           "version": "Version", "updated": "Updated", "license": "License", "close": "Close",
           "scan": "Scan the code with your phone to download the app", "sha": "SHA-256 checksums to verify the files", "copy": "Copy", "copied": "Copied ✓",
           "cli_hint": "A terminal tool: install instructions are on its GitHub page.",
           "gen": "List updated automatically from GitHub on", "live": "Checked for news directly on GitHub at", "new": "New", "latest": "Latest releases", "fork": "Modified version of another project",
           "kinds": {"apk": "APK", "appimage": "AppImage", "deb": "DEB", "rpm": "RPM", "flatpak": "Flatpak",
                     "snap": "Snap", "windows": "Windows", "mac": "macOS"},
           "sys": "Your system:", "fams": {"deb": "Debian / Ubuntu / Mint", "rpm": "Fedora / openSUSE",
                                           "atomic": "GNUTUX OS / atomic", "other": "Other distribution"},
           "best": "Best for your system"},
}

# Font Awesome Free icons, inlined (tools/fa.py).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fa import fa  # noqa: E402

ICONS = {"desktop": ("linux", "brands"), "android": ("android", "brands"), "web": ("globe", "solid"),
         "cli": ("terminal", "solid"), "all": ("table-cells-large", "solid"), "search": ("magnifying-glass", "solid")}


def svg(name, cls="ic"):
    n, style = ICONS[name]
    return fa(n, style, cls)


def e(s):
    return html.escape(str(s), quote=True)


def letter_icon(name):
    s = re.sub(r"^(GT[-_ ]|gt[-_])", "", name).strip() or name
    return s[0].upper()


def rel(page, target):
    """Relative URL from a page to a file or folder of the same site."""
    return os.path.relpath(target, page.parent).replace(os.sep, "/")


def render_page(k, data, pages):
    t, page = T[k], pages[k]
    media = CFG.get("media_url") or rel(page, OUT) + "/"
    title, sub = CFG["title"][k], CFG["subtitle"][k]
    apps = data["apps"]
    plat_name = {p: (ar if k == "ar" else en) for p, ar, en in PLATFORMS}
    cats = [(c, ar if k == "ar" else en) for c, ar, en in CATEGORIES]
    counts = {p: sum(p in a["platforms"] for a in apps) for p, *_ in PLATFORMS}

    def card(a):
        icon = (f'<img src="{e(media + a["icon"])}" alt="" loading="lazy">' if a["icon"]
                else f'<span class="letter">{e(letter_icon(a["name"]["en"]))}</span>')
        badges = "".join(f'<span class="pl" title="{e(plat_name[p])}">{svg(p)}{e(plat_name[p])}</span>'
                         for p in a["platforms"])
        q = " ".join([a["id"], a["name"]["ar"], a["name"]["en"], a["desc"]["ar"], a["desc"]["en"]]).lower()
        return (f'<button type="button" class="app" data-id="{e(a["id"])}" data-plat="{e(" ".join(a["platforms"]))}" '
                f'data-q="{e(q)}"><span class="ico">{icon}</span><span class="txt"><b>{e(a["name"][k])}</b>'
                f'<span class="desc">{e(a["desc"][k])}</span><span class="pls">{badges}</span></span></button>')

    sections = []
    # The newest releases first, as a list of their own (the desktop store has
    # the same); its cards also stay in their category.
    newest = sorted((a for a in apps if a.get("released")), key=lambda a: a["released"], reverse=True)[:LATEST]
    if newest:
        sections.append(f'<section class="cat latest" data-cat="latest"><h2>{e(t["latest"])} <span class="n">{len(newest)}</span></h2>'
                        f'<div class="st-grid">{"".join(card(a) for a in newest)}</div></section>')
    for c, label in cats:
        items = [a for a in apps if a["category"] == c]
        if items:
            sections.append(f'<section class="cat" data-cat="{c}"><h2>{e(label)} <span class="n">{len(items)}</span></h2>'
                            f'<div class="st-grid">{"".join(card(a) for a in items)}</div></section>')
    plat_chips = [f'<button type="button" class="chip on" data-plat="all">{svg("all")}{e(t["all"])} '
                  f'<span class="n">{len(apps)}</span></button>']
    plat_chips += [f'<button type="button" class="chip" data-plat="{p}">{svg(p)}{e(plat_name[p])} '
                   f'<span class="n">{counts[p]}</span></button>' for p, *_ in PLATFORMS if counts[p]]
    cat_chips = [f'<button type="button" class="chip on" data-cat="all">{e(t["all"])}</button>']
    if newest:
        cat_chips.append(f'<button type="button" class="chip" data-cat="latest">{e(t["latest"])}</button>')
    cat_chips += [f'<button type="button" class="chip" data-cat="{c}">{e(label)}</button>'
                  for c, label in cats if any(a["category"] == c for a in apps)]

    public = [{key: a[key] for key in ("id", "name", "desc", "category", "platforms", "repo", "web", "page", "icon", "shots",
                                         "qr", "version", "released", "updated", "license", "fork", "assets")} | {"pushed": a.get("pushed", "")}
              for a in apps]
    payload = json.dumps({"apps": public, "t": {key: t[key] for key in (
        "download", "open", "source", "page", "version", "updated", "license", "close", "scan", "sha", "copy",
        "copied", "cli_hint", "fork", "kinds", "sys", "fams", "best", "live", "new")}, "plat": plat_name, "media": media, "lang": k,
        # for the live check in the browser (web/store.js)
        "owner": data.get("owner", OWNER), "skipped": data.get("skipped", []), "cats": cats,
        "keywords": KEYWORDS, "kinds": ASSET_KINDS},
        ensure_ascii=False).replace("</", "<\\/")
    a = rel(page, ASSETS) + "/"
    brand = CFG["brand"]

    def link(href):  # absolute, or a path of the site relative to store.json
        return href if re.match(r"https?://|#", href) else rel(page, ROOT / href) + ("/" if href.endswith("/") else "")

    nav = "".join(f'<a href="{e(link(n["href"][k]))}">{e(n["label"][k])}</a>' for n in CFG.get("nav", []))
    others = "".join(f'<a class="lang" hreflang="{o}" href="{e(re.sub("index.html$", "", rel(page, pages[o])) or "./")}">'
                     f'{e(T[o]["lang_name"])}</a>' for o in pages if o != k)
    home = link(brand["home"][k]) if brand.get("home") else "./"
    styles = "".join(f'<link rel="stylesheet" href="{a}{e(f)}">\n' for f in CFG.get("styles", ["base.css"]) + ["store.css"])
    note = CFG.get("note", {}).get(k, "")  # HTML, written by the store's owner
    gen = (data.get("generated") or "")[:10]
    return f"""<!doctype html>
<html lang="{k}" dir="{t['dir']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(sub)}">
<link rel="icon" href="{a}{e(brand.get('favicon', 'favicon.png'))}">
{styles}</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="{e(home)}"><img src="{a}{e(brand['logo'])}" alt="">{e(brand['name'][k])}</a>
  <nav>{nav}</nav>
  {others}
</div></header>
<main class="store"><div class="wrap">
<div class="intro">
  <h1>{e(title)}</h1>
  <p>{e(sub)}</p>
</div>
<div class="controls">
  <label class="search">{svg("search")}<input id="q" type="search" placeholder="{e(t['search'])}" autocomplete="off"></label>
  <div class="chips" id="plats">{''.join(plat_chips)}</div>
  <div class="chips small" id="cats">{''.join(cat_chips)}</div>
</div>
<div id="sections">{''.join(sections)}</div>
<p class="empty" id="empty" hidden>{e(t['empty'])}</p>
<p class="foot">{note}{"<br>" if note else ""}{e(t['gen'])} <span dir="ltr">{e(gen)}</span><span id="live" hidden></span></p>
</div></main>
<dialog id="dlg"><div class="dlg-in" id="dlgbody"></div></dialog>
<script id="data" type="application/json">{payload}</script>
<script src="{a}store.js"></script>
</body>
</html>
"""


def render():
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    ASSETS.mkdir(parents=True, exist_ok=True)
    for f in ["store.css", "store.js"] + [f for f in CFG.get("styles", ["base.css"]) if (WEB / f).exists()]:
        shutil.copyfile(WEB / f, ASSETS / f)
    pages = {k: ROOT / p for k, p in CFG["pages"].items()}
    for k, out in pages.items():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_page(k, data, pages), encoding="utf-8")
        print(out.relative_to(ROOT))


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "all"
    if step in ("fetch", "all"):
        fetch()
    if step in ("render", "all"):
        render()
