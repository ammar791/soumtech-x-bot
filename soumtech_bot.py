#!/usr/bin/env python3
"""
بوت سومتك على X
- يقرأ المزادات الحالية والقادمة من soum.tech
- لكل مزاد جديد يفتح Issue في GitHub فيه نص التغريدة والصورة (يوصلك إيميل)
- ترد على الإيميل بكلمة "نشر" ← تنزل التغريدة مع صورة المزاد
- ترد بكلمة "لا" ← تنلغى
مكتبات بايثون الأساسية فقط، ما يحتاج تثبيت شي.
"""
import base64, hashlib, json, os, re, subprocess, sys, time, uuid
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://soum.tech"
IMG_BASE = "https://axs1msfgyhit.compat.objectstorage.me-jeddah-1.oraclecloud.com/soom-prod-bucket-public"
TABS = ["current", "upcoming"]
STATE_FILE = "state.json"
LABEL = "مزاد-جديد"
UA = "Mozilla/5.0 (SoumTech X bot)"

GH_REPO = os.environ.get("GITHUB_REPOSITORY", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")

DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]  # Python: Monday=0
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
TEASERS = ["لا تفوتوا فرصة المشاركة في", "استعدوا للمنافسة في", "ترقبوا انطلاق"]
RIYADH = timezone(timedelta(hours=3))


# ---------- HTTP ----------
def http(method, url, headers=None, data=None, timeout=60):
    req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def gh(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    status, raw = http(method, f"https://api.github.com/repos/{GH_REPO}{path}", {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }, data)
    if status >= 300:
        raise RuntimeError(f"GitHub {method} {path} -> {status}: {raw[:300]!r}")
    return json.loads(raw) if raw else None


# ---------- قراءة المزادات ----------
def revive(data):
    """فك تنسيق بيانات SvelteKit (devalue)."""
    cache = {}

    def h(i):
        if i == -1:
            return None
        if i in cache:
            return cache[i]
        v = data[i]
        if isinstance(v, list):
            o = []
            cache[i] = o
            o.extend(h(x) for x in v)
        elif isinstance(v, dict):
            o = {}
            cache[i] = o
            for k, x in v.items():
                o[k] = h(x)
        else:
            o = v
        cache[i] = o
        return o

    return h(0)


def fetch_tab(tab):
    out, page, last = [], 1, 1
    while page <= last and page <= 5:
        status, raw = http("GET", f"{BASE}/__data.json?tab={tab}&page={page}")
        if status != 200:
            raise RuntimeError(f"soum.tech {tab} page {page} -> {status}")
        j = json.loads(raw)
        node = next((n for n in (revive(x["data"]) for x in j.get("nodes", []) if x and x.get("data"))
                     if isinstance(n, dict) and "auctions" in n), None)
        if not node:
            break
        out.extend(node["auctions"])
        last = (node.get("meta") or {}).get("lastPage") or 1
        page += 1
    return out


# ---------- صياغة التغريدة ----------
def fmt_date(s):
    if not s:
        return ""
    d = datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(RIYADH)
    h = d.hour
    period = "صباحًا" if h < 12 else "ظهرًا" if h < 15 else "عصرًا" if h < 18 else "مساءً"
    return f"يوم {DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year} الساعة {(h % 12) or 12}:{d.minute:02d} {period}"


def marketing_line(cat, count, extra=""):
    c = (cat or "").strip()
    one = not count or count <= 1
    if "لوح" in c or "لوح" in extra:
        return "لوحةٌ مميزة برقم استثنائي يعكس التفرّد والتميّز" if one else "لوحاتٌ مميزة بأرقام استثنائية تعكس التفرّد والتميّز"
    if any(w in extra for w in ("أرقام", "ارقام", "رقم", "جوال", "هاتف")):
        return "رقم هاتف مميز برقم يعكس التفرّد" if one else "أرقام هواتف مميزة تعكس التفرّد"
    if "عقار" in c:
        return "فرصةٌ عقارية واعدة في موقع استراتيجي تجمع بين القيمة والعائد" if one else "فرصٌ عقارية واعدة في مواقع استراتيجية تجمع بين القيمة والعائد"
    if "مركب" in c:
        return "مركبةٌ بمواصفات مميزة وفرصةٌ تنافسية للمستثمرين والأفراد" if one else "مركباتٌ متنوعة بمواصفات مميزة وفرصٌ تنافسية للمستثمرين والأفراد"
    if "منقول" in c:
        return "أصولٌ ومعداتٌ بحالة جيدة وقيمة تنافسية تلبي تطلعات أصحاب الأعمال"
    if "فن" in c:
        return "قطعةٌ فنية نادرة تجمع بين الأصالة والقيمة الاستثمارية" if one else "مقتنياتٌ فنية نادرة تجمع بين الأصالة والقيمة الاستثمارية"
    if "لوح" in c:
        return "لوحةٌ مميزة برقم استثنائي يعكس التفرّد والتميّز" if one else "لوحاتٌ مميزة بأرقام استثنائية تعكس التفرّد والتميّز"
    return "فرصةٌ استثمارية مميزة بقيمة تنافسية" if one else "فرصٌ استثمارية مميزة بقيم تنافسية"


def short_line(cat, count, extra, city):
    """سطر قصير بأسلوب تغريدات سومتك المعتادة."""
    c = (cat or "").strip()
    one = not count or count <= 1
    frm = f" من {city}" if city else ""
    if "لوح" in c or "لوح" in extra:
        return ("لوحة مميزة برقم استثنائي" if one else "لوحات مميزة بأرقام استثنائية") + " !"
    if any(w in extra for w in ("أرقام", "ارقام", "رقم", "جوال", "هاتف")):
        return ("رقم هاتف مميز" if one else "أرقام هواتف مميزة") + " !"
    if "عقار" in c:
        return ("فرصة عقارية نوعية" if one else "فرص عقارية نوعية") + frm + " !"
    if "مركب" in c:
        return ("مركبة مميزة" if one else "مركبات متنوعة") + frm + " !"
    if "منقول" in c:
        return "أصول ومعدات متنوعة" + frm + " !"
    if "فن" in c:
        return ("قطعة فنية نادرة" if one else "مقتنيات فنية نادرة") + frm + " !"
    return ("فرصة نوعية" if one else "فرص نوعية") + frm + " !"


def short_date(s):
    if not s:
        return ""
    d = datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(RIYADH)
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def build_text(a, tab):
    n = (a.get("name") or "").strip()
    name = n[4:].strip() if n.startswith("مزاد ") else n
    city = (a.get("cityName") or "").strip()
    extra = f"{n} {a.get('targetName') or ''}"
    lines = [f'انطلق مزاد "{name}"' if tab == "current" else f'ترقبوا مزاد "{name}"']
    if a.get("isInfath"):
        lines.append("تحت إشراف مركز الإسناد والتصفية إنفاذ")
    lines.append(short_line(a.get("categoryTitle"), a.get("noOfAuctions"), extra, city))
    lines.append("")
    if tab == "current":
        lines.append(f"ينتهي المزاد {short_date(a.get('endDate'))}،")
    else:
        lines.append(f"يبدأ المزاد {short_date(a.get('startDate'))}،")
    lines.append("إلكترونياً عبر منصة سومتك")
    return "\n".join(lines)


# ---------- X (OAuth 2.0 مع refresh token) ----------
TOKEN_FILE = "token.enc"   # الـ refresh token مشفّر بـ X_CLIENT_SECRET (المستودع عام)
_access_token = None


def _openssl(args, data):
    r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-a", "-A", *args,
                        "-pass", "env:X_CLIENT_SECRET"], input=data, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("openssl: " + r.stderr.decode(errors="ignore"))
    return r.stdout


def _seed_hash():
    return hashlib.sha256(os.environ.get("X_REFRESH_TOKEN", "").encode()).hexdigest()[:16]


def get_access_token(state):
    """يجدد التوكن. X يغيّر الـ refresh token كل مرة، فنحفظ الجديد مشفّر في المستودع."""
    global _access_token
    if _access_token:
        return _access_token
    seed = _seed_hash()
    if os.path.exists(TOKEN_FILE) and state.get("seed_hash") == seed:
        with open(TOKEN_FILE, "rb") as f:
            refresh = _openssl(["-d"], f.read().strip()).decode().strip()
    else:  # أول مرة أو انحط refresh token جديد في الـ secrets
        refresh = os.environ["X_REFRESH_TOKEN"].strip()
    cid, csec = os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]
    body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": refresh, "client_id": cid}).encode()
    basic = base64.b64encode(f"{cid}:{csec}".encode()).decode()
    status, raw = http("POST", "https://api.x.com/2/oauth2/token",
                       {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"}, body)
    if status >= 300:
        raise RuntimeError(f"تجديد توكن X فشل {status}: {raw[:300]!r}")
    j = json.loads(raw)
    if j.get("refresh_token"):
        with open(TOKEN_FILE, "wb") as f:
            f.write(_openssl([], j["refresh_token"].encode()))
        state["seed_hash"] = seed
        save_state(state)  # نحفظ فورًا عشان ما يضيع التوكن الجديد
    _access_token = j["access_token"]
    return _access_token


def x_upload_image(img_url, token):
    status, img = http("GET", img_url)
    if status != 200:
        raise RuntimeError(f"تحميل الصورة فشل {status}")
    ext = img_url.rsplit(".", 1)[-1].lower()
    mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/jpeg")
    b = uuid.uuid4().hex
    body = (
        f"--{b}\r\nContent-Disposition: form-data; name=\"media_category\"\r\n\r\ntweet_image\r\n"
        f"--{b}\r\nContent-Disposition: form-data; name=\"media\"; filename=\"auction.{ext}\"\r\nContent-Type: {mime}\r\n\r\n"
    ).encode() + img + f"\r\n--{b}--\r\n".encode()
    url = "https://api.x.com/2/media/upload"
    status, raw = http("POST", url, {"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={b}"}, body)
    if status >= 300:
        raise RuntimeError(f"رفع الصورة لـ X فشل {status}: {raw[:300]!r}")
    j = json.loads(raw)
    return (j.get("data") or {}).get("id") or j.get("media_id_string")


def x_post(text, token, media_id=None):
    url = "https://api.x.com/2/tweets"
    payload = {"text": text}
    if media_id:
        payload["media"] = {"media_ids": [media_id]}
    status, raw = http("POST", url, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                       json.dumps(payload).encode())
    if status >= 300:
        raise RuntimeError(f"نشر التغريدة فشل {status}: {raw[:300]!r}")
    return json.loads(raw)["data"]["id"]


# ---------- الحالة ----------
def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return None


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


# ---------- الخطوات ----------
def make_issue(item):
    meta = json.dumps({"key": item["key"], "text": item["text"], "image": item["image"]}, ensure_ascii=False)
    meta_b64 = base64.b64encode(meta.encode()).decode()
    img_md = f"![صورة المزاد]({item['image']})\n\n" if item["image"] else ""
    body = (
        "## تغريدة جديدة تنتظر موافقتك\n\n"
        f"{img_md}```\n{item['text']}\n```\n\n"
        "**للموافقة:** رد على هذا الإيميل (أو اكتب تعليق هنا) بكلمة: **نشر**\n\n"
        "**للتعديل:** اكتب **نشر** في أول سطر، وتحتها النص الجديد كامل.\n\n"
        "**للإلغاء:** رد بكلمة: **لا**\n\n"
        f"<!-- SOUMTECH:{meta_b64} -->"
    )
    kind = "حالي" if item["tab"] == "current" else "قادم"
    gh("POST", "/issues", {"title": f"[{kind}] {item['name'].strip()}", "body": body, "labels": [LABEL]})


def read_meta(issue_body):
    m = re.search(r"<!-- SOUMTECH:([A-Za-z0-9+/=]+) -->", issue_body or "")
    return json.loads(base64.b64decode(m.group(1)).decode()) if m else None


def first_line(s):
    for line in (s or "").splitlines():
        t = line.strip().strip("*").strip()
        if t:
            return t
    return ""


def custom_text(body):
    """لو كتبت بعد كلمة "نشر" نص جديد، نستخدمه بدل النص الجاهز."""
    lines = (body or "").splitlines()
    out, started = [], False
    for line in lines:
        t = line.strip()
        if not started:
            if t:
                started = True  # هذا سطر "نشر" نفسه
            continue
        if t.startswith(">") or re.match(r"^(في|On)\s.*(كتب|wrote)", t) or t.startswith("--"):
            break  # بداية الاقتباس من إيميل GitHub
        out.append(line.rstrip())
    text = "\n".join(out).strip()
    return text or None


def process_approvals(state):
    issues = gh("GET", f"/issues?state=open&labels={urllib.parse.quote(LABEL)}&per_page=50")
    for iss in issues:
        meta = read_meta(iss.get("body"))
        if not meta:
            continue
        comments = gh("GET", f"/issues/{iss['number']}/comments?per_page=100")
        decision, override = None, None
        for c in comments:
            if c.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR"):
                continue
            w = first_line(c.get("body"))
            if w.startswith("لا"):
                decision = "no"
            elif w in ("نشر", "انشر", "✅") or w.startswith("نشر") or w.startswith("انشر"):
                decision = "yes"
                override = custom_text(c.get("body"))
        if decision == "no":
            gh("POST", f"/issues/{iss['number']}/comments", {"body": "❌ تم الإلغاء، ما نزلت التغريدة."})
            gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "not_planned"})
            print(f"#{iss['number']} ملغي")
        elif decision == "yes":
            try:
                token = get_access_token(state)
                media_id = x_upload_image(meta["image"], token) if meta.get("image") else None
                tid = x_post(override or meta["text"], token, media_id)
            except Exception as e:
                gh("POST", f"/issues/{iss['number']}/comments",
                   {"body": f"⚠️ صار خطأ وقت النشر، بيحاول مرة ثانية بالتشغيل الجاي:\n```\n{e}\n```"})
                print(f"#{iss['number']} خطأ: {e}", file=sys.stderr)
                continue
            gh("POST", f"/issues/{iss['number']}/comments", {"body": f"✅ نزلت التغريدة: https://x.com/i/web/status/{tid}"})
            gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
            print(f"#{iss['number']} انتشرت {tid}")


def check_new(state):
    first_run = state is None
    state = state or {"seen": []}
    seen = set(state["seen"])
    new = []
    for tab in TABS:
        for a in fetch_tab(tab):
            key = f"{tab}:{a['id']}"
            if key in seen:
                continue
            seen.add(key)
            img = a.get("banner") or a.get("targetBanner")
            new.append({"key": key, "tab": tab, "name": a.get("name") or "",
                        "text": build_text(a, tab), "image": IMG_BASE + img if img else None})
    if first_run:
        print(f"أول تشغيل: سجلت {len(new)} مزاد موجود بدون إنشاء طلبات.")
    else:
        for item in new:
            make_issue(item)
            print("طلب موافقة جديد:", item["key"])
    state["seen"] = sorted(seen)[-2000:]
    state["last_run_day"] = datetime.now(RIYADH).strftime("%Y-%m-%d")  # يحافظ على نشاط المستودع
    return state


REDIRECT_URI = "https://github.com/ammar791/soumtech-x-bot"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"


def authorize():
    """ربط X بصلاحية رفع الصور. الكود يوصل مشفّر بمفتاح RSA مؤقت، فما يظهر للعامة."""
    verifier = base64.urlsafe_b64encode(os.urandom(48)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    st = uuid.uuid4().hex
    subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", "/tmp/k.pem"], check=True, capture_output=True)
    pub = subprocess.run(["openssl", "pkey", "-in", "/tmp/k.pem", "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
    url = "https://x.com/i/oauth2/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": os.environ["X_CLIENT_ID"], "redirect_uri": REDIRECT_URI,
        "scope": SCOPES, "state": st, "code_challenge": challenge, "code_challenge_method": "S256"})
    iss = gh("POST", "/issues", {"title": "ربط حساب X", "body":
        f"افتح الرابط ووافق:\n\n{url}\n\n<!-- PUBKEY:{base64.b64encode(pub).decode()} -->"})
    num = iss["number"]
    print("AUTH_ISSUE", num, flush=True)
    deadline = time.time() + 600
    code = None
    while time.time() < deadline and not code:
        time.sleep(2)
        for c in gh("GET", f"/issues/{num}/comments?per_page=100"):
            m = re.search(r"ENC:([A-Za-z0-9+/=]+)", c.get("body") or "")
            if not m:
                continue
            with open("/tmp/c.bin", "wb") as f:
                f.write(base64.b64decode(m.group(1)))
            r = subprocess.run(["openssl", "pkeyutl", "-decrypt", "-inkey", "/tmp/k.pem", "-in", "/tmp/c.bin",
                                "-pkeyopt", "rsa_padding_mode:oaep", "-pkeyopt", "rsa_oaep_md:sha256",
                                "-pkeyopt", "rsa_mgf1_md:sha256"], capture_output=True)
            if r.returncode != 0:
                continue
            got_code, _, got_state = r.stdout.decode().partition("|")
            if got_state == st:
                code = got_code
    if not code:
        raise RuntimeError("ما وصل الكود خلال 10 دقائق")
    cid, csec = os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]
    body = urllib.parse.urlencode({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI,
                                   "code_verifier": verifier, "client_id": cid}).encode()
    basic = base64.b64encode(f"{cid}:{csec}".encode()).decode()
    status, raw = http("POST", "https://api.x.com/2/oauth2/token",
                       {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"}, body)
    if status >= 300:
        gh("POST", f"/issues/{num}/comments", {"body": f"⚠️ فشل الربط {status}"})
        raise RuntimeError(f"تبديل الكود فشل {status}: {raw[:300]!r}")
    j = json.loads(raw)
    with open(TOKEN_FILE, "wb") as f:
        f.write(_openssl([], j["refresh_token"].encode()))
    state = load_state() or {"seen": []}
    state["seed_hash"] = _seed_hash()
    save_state(state)
    gh("POST", f"/issues/{num}/comments", {"body": f"✅ تم ربط X. الصلاحيات: {j.get('scope')}"})
    gh("PATCH", f"/issues/{num}", {"state": "closed"})


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    if mode == "authorize":
        authorize()
        return
    if mode == "preview":  # تجربة محلية: يطبع التغريدات بدون أي نشر
        for tab in TABS:
            for a in fetch_tab(tab):
                print(f"===== {tab}:{a['id']} =====\n{build_text(a, tab)}\n")
        return
    state = check_new(load_state())
    save_state(state)
    process_approvals(state)


if __name__ == "__main__":
    main()
