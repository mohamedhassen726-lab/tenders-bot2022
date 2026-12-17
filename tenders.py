from datetime import datetime, timedelta
import html, json, os, re, time, requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9226211428:AAEjU9CbdH8q2TQcYvi84YuVqW8LaKx_35w")
CHAT_ID = os.environ.get("CHAT_ID", "@tenders_portal_eg_MH")
TG_BASE = "".join(["https://", "api.telegram.org/bot", BOT_TOKEN, "/sendMessage"])
PORTAL_URL = "".join(["https://", "gcs.digitalegypt.gov.eg/Landing/Tenders"])
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "tenders_history.json")
NL = chr(10)

GOVS = [
    (1, "1️⃣ كفر الشيخ ومراكزها", ["كفر الشيخ", "دسوق", "بلطيم", "برج البرلس", "الحامول", "مطوبس", "سيدي سالم", "سيدي غازي", "قلين", "مسير"], ["بيلا", "فوه", "الرياض"]),
    (2, "2️⃣ الغربية وطنطا ومراكزها", ["الغربية", "طنطا", "المحلة", "زفتى", "كفر الزيات", "السنطة", "بسيون", "سمنود", "قطور"], []),
    (3, "3️⃣ البحيرة ودمنهور ومراكزها", ["البحيرة", "دمنهور", "كفر الدوار", "إيتاي البارود", "رشيد", "إدكو", "أبو حمص", "الدلنجات", "كوم حمادة", "وادي النطرون", "المحمودية", "الرحمانية", "شبراخيت", "حوش عيسى", "أبو المطامير", "النوبارية"], ["بدر"]),
    (4, "4️⃣ الدقهلية والمنصورة ومراكزها", ["الدقهلية", "المنصورة", "ميت غمر", "طلخا", "السنبلاوين", "بلقاس", "دكرنس", "المنزلة", "شربين", "منية النصر", "بني عبيد", "ميت سلسيل", "الجمالية", "المطرية", "تمي الأمديد", "نبروه", "جمصة", "محلة دمنة"], ["أجا"]),
    (5, "5️⃣ الإسكندرية ومناطقها", ["الإسكندرية", "برج العرب", "العامرية", "المنتزه", "أبو قير", "العجمي", "الدخيلة", "سموحة", "سيدي جابر"], [])
]
REQ = ["توريد", "توريدات", "تركيب", "تركيبات", "كتابيه", "كتابي", "مكتبيه", "مكتبي", "مكاتب", "سباكه", "احبار", "حبر", "حباره", "حبارات", "نجاره", "ادوات", "اداه", "منظفات", "منظف", "نظافه", "قطع غيار", "قطع الغيار", "قطعه غيار", "قطعه الغيار", "مستلزمات", "مستلزم", "احتياجات", "احتياج", "خامات", "خامه", "شراء", "طبع", "طباعه", "ورق", "اوراق", "ورقيات", "ورقيه", "مطبوعات", "مطبوعه", "اختام", "ختم", "ختامه", "كمبيوتر", "كمبيوترات", "حاسب", "حاسبات", "حاسب الي", "الحاسب الالي", "جهاز حاسب", "اجهزه حاسب", "لاب توب", "كهرباء", "كهربائيه", "كهربيه", "اناره", "كشافات", "كشاف", "لمبات", "ليد", "كابلات", "كابل", "اسلاك", "سلك", "لوحات توزيع", "قواطع", "مفاتيح", "برايز", "اعمدة اناره", "محولات", "بطاريات", "مولدات", "قرطاسيه", "مهمات", "تجهيزات", "تجهيز", "اثاث", "مفروشات", "حداده", "بويات", "دهانات", "صيانه", "اصلاح", "ملابس", "زي", "اجهزه", "ماكينات", "ماكينه", "تصوير", "سجلات", "دفاتر"]
EXCL = ["تاجير", "استئجار", "ايجار", "انشاء", "بناء", "ترميم", "استغلال", "هدم", "ازاله", "مزاد", "بيع", "حق انتفاع", "نقل", "تقديم خدمات", "خدمات"]

def norm(t):
    t = re.sub(r"[\u064B-\u065F\u0640]", "", t or "")
    return re.sub(r"ى", "ي", re.sub(r"ة", "ه", re.sub(r"[إأآا]", "ا", t))).strip()

def comp(t): return re.sub(r"[\s\-_/\\.,،()]+", "", norm(t))
N_REQ, N_EXCL = [comp(x) for x in REQ], [comp(x) for x in EXCL]
P_GOVS = [(p, t, [comp(x) for x in c], [comp(x) for x in s]) for p, t, c, s in GOVS]

def get_gov(ent, proc):
    comb = f"{ent} {proc}"
    cc, ws = comp(comb), re.findall(r"[\w\u0600-\u06FF]+", norm(comb))
    for p, t, nc, ns in P_GOVS:
        if any(x in cc for x in nc) or any(w in (s, "ب"+s, "ل"+s, "ال"+s, "بال"+s, "لل"+s) for w in ws for s in ns): return p, t
    return None, None

def parse_dt(s):
    m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", s) or re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", s)
    if m:
        g = list(map(int, m.groups()))
        try: return datetime(g[0], g[1], g[2]) if g[0] > 1000 else datetime(g[2], g[1], g[0])
        except Exception: pass
    return None

def valid_row(ent, proc, dl):
    if get_gov(ent, proc)[0] is None: return False
    cp, ws = comp(proc), re.findall(r"[\w\u0600-\u06FF]+", norm(proc))
    if not (any(len(k) >= 5 and k in cp for k in N_REQ) or any(w in (k, "ال"+k, "و"+k, "وال"+k, "ب"+k, "بال"+k, "ل"+k, "لل"+k) for w in ws for k in N_REQ)): return False
    if any(len(e) >= 5 and e in cp for e in N_EXCL) or any(w in (e, "ال"+e, "و"+e, "وال"+e, "ب"+e, "بال"+e, "ل"+e, "لل"+e) for w in ws for e in N_EXCL): return False
    dt = parse_dt(dl)
    return not (dt and dt < datetime.now() - timedelta(days=1))

def send_tg(msg):
    for attempt in range(3):
        try:
            r = requests.post(TG_BASE, data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=30)
            if r.status_code == 200 and r.json().get("ok"): return True
            if r.status_code == 429: time.sleep(r.json().get("parameters", {}).get("retry_after", 5))
        except Exception as e:
            print("TG Error:", e)
            time.sleep(2)
    return False

def save_db_safe(data):
    tmp = DB_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB_FILE)
def go_next_page(driver):
    for _ in range(5):
        try:
            pe = driver.find_element(By.XPATH, "//*[contains(text(), 'عرض صفحة')]")
            cur = pe.text.strip()
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", pe)
            time.sleep(1)
            cont = pe.find_element(By.XPATH, "./..")
            cands = cont.find_elements(By.XPATH, ".//a | .//button | .//i | .//span[not(contains(text(), 'عرض صفحة'))]") + cont.find_element(By.XPATH, "./..").find_elements(By.XPATH, ".//a | .//button | .//i")
            for cand in cands:
                try:
                    driver.execute_script("arguments[0].click();", cand)
                    time.sleep(3.5)
                    if driver.find_element(By.XPATH, "//*[contains(text(), 'عرض صفحة')]").text.strip() != cur: return True
                except Exception: continue
        except Exception: time.sleep(2)
    return False

def run_scraper():
       opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--blink-settings=imagesEnabled=false")
    opts.add_argument("--window-size=1920,1080")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    driver.set_page_load_timeout(300)
    driver.command_executor.set_timeout(300)

    try:
        now = datetime.now()
        today, t_lbl = now.strftime("%Y-%m-%d"), ("صباحاً" if now.hour < 12 else "مساءً")
        send_tg(f"🔍 <b>بداية الفحص الشامل V2 (500 صفحة كاملة) - {today} ({t_lbl})...</b>")
        db = json.load(open(DB_FILE, "r", encoding="utf-8")) if os.path.exists(DB_FILE) else {"_meta": {}}
        if "_meta" not in db: db["_meta"] = {}
        driver.get(PORTAL_URL)
        time.sleep(6)
        driver.execute_script("arguments[0].click();", WebDriverWait(driver, 25).until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'بحث')]"))))
        time.sleep(5)
        total_site_pages = 500
        try:
            m_pg = re.search(r"من\s*(\d+)", driver.find_element(By.XPATH, "//*[contains(text(), 'عرض صفحة')]").text)
            if m_pg: total_site_pages = int(m_pg.group(1))
        except Exception: pass
        page, seen, items = 1, set(), []
        while page <= total_site_pages:
            print(f"فحص صفحة {page} من {total_site_pages}...")
            rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
            if not rows:
                time.sleep(3)
                rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
                if not rows: break
            for r in rows:
                try:
                    c = r.find_elements(By.TAG_NAME, "td")
                    if len(c) >= 6:
                        proc, ent, pub, dl = c[1].text.strip(), c[2].text.strip(), c[3].text.strip(), c[4].text.strip()
                        if not valid_row(ent, proc, dl): continue
                        uid = f"{comp(proc)}|{comp(ent)}"
                        if uid in seen: continue
                        seen.add(uid)
                        links = c[6].find_elements(By.TAG_NAME, "a") if len(c) > 6 else []
                        lnk = links[0].get_attribute("href") if links else PORTAL_URL
                        prio, gtitle = get_gov(ent, proc)
                        if uid not in db:
                            db[uid] = {"proc_name": proc, "entity": ent, "deadline": dl, "link": lnk, "first_seen": today, "last_seen": today}
                            st, badge = "new", "🆕 <b>جديدة اليوم</b>"
                        else:
                            old_dl = db[uid].get("deadline", "")
                            db[uid]["last_seen"] = today
                            if old_dl != dl:
                                db[uid]["deadline"] = dl
                                st, badge = "upd", f"⚡ <b>تم تعديل الموعد (بدلاً من {html.escape(old_dl)})</b>"
                            else:
                                days = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(db[uid]["first_seen"], "%Y-%m-%d")).days
                                if days == 0: st, badge = "new", "🆕 <b>جديدة اليوم</b>"
                                elif 1 <= days <= 6: st, badge = "upd", f"🔄 <b>تذكير مستمر (يوم {days+1} من 7)</b>"
                                else: st, badge = "old", "📁 <b>قديمة</b>"
                        dt = parse_dt(dl)
                        days_left = (dt.date() - now.date()).days if dt else 999
                        urg = bool(dt and 0 <= days_left <= 3)
                        utxt = f" ⚠️ <b>(عاجل: متبقي {days_left} يوم!)</b>" if urg else ""
                        items.append({"p": prio, "gt": gtitle, "st": st, "urg": urg, "dleft": days_left, "b": badge+utxt, "proc": html.escape(proc), "ent": html.escape(ent), "pub": html.escape(pub), "dl": html.escape(dl), "lnk": lnk})
                except Exception: continue
            if page == total_site_pages or not go_next_page(driver): break
            page += 1
        save_db_safe(db)
        act = sorted([x for x in items if x["st"] in ("new", "upd")], key=lambda x: (x["p"], x["dleft"], 0 if x["st"] == "new" else 1))
        cg, rep = None, f"📋 <b>نشرة المناقصات V2 المرتبة جغرافياً ({today} - {t_lbl}):</b>{NL}{NL}"
        for it in act:
            hdr = f"{NL}{'='*20}{NL}🏛 <b>{it['gt']}</b>{NL}{'='*20}{NL}{NL}" if it["gt"] != cg else ""
            cg = it["gt"]
            blk = f"{hdr}{it['b']}{NL}🔹 <b>العملية:</b> {it['proc']}{NL}🏢 <b>الجهة:</b> {it['ent']}{NL}📆 <b>النشر:</b> {it['pub']} | 📅 <b>آخر موعد:</b> {it['dl']}{NL}🔗 <a href='{it['lnk']}'>عرض التفاصيل</a>{NL}{'-'*18}{NL}"
            if len(rep) + len(blk) > 3800: send_tg(rep); rep = ""
            rep += blk
        if act and rep.strip(): send_tg(rep)
        nc, uc, oc, gc = sum(1 for x in items if x["st"]=="new"), sum(1 for x in items if x["st"]=="upd"), sum(1 for x in items if x["st"]=="old"), sum(1 for x in items if x["urg"])
        scan_status = f"✅ مكتمل 100% ({page}/{total_site_pages} صفحة)" if page >= total_site_pages else f"⚠️ جزئي (توقف عند {page} من {total_site_pages} صفحة)"
        brk = "".join([f"• <b>{t}:</b> 🆕 جديد: {sum(1 for x in items if x['p']==p and x['st']=='new')} | 🔄 مستحدث: {sum(1 for x in items if x['p']==p and x['st']=='upd')} | 📁 قديم: {sum(1 for x in items if x['p']==p and x['st']=='old')}{NL}" for p, t, _, _ in GOVS])
        send_tg(f"📊 <b>ملخص الفحص V2 - {today}</b>{NL}📌 <b>حالة الفحص:</b> {scan_status}{NL}{'━'*22}{NL}🆕 <b>الجديد:</b> {nc} | 🔄 <b>المستحدث/المعدل:</b> {uc} | 📁 <b>القديم:</b> {oc} | ⚠️ <b>العاجل:</b> {gc}{NL}{'━'*22}{NL}{brk}{'━'*22}{NL}✅ <b>الإجمالي الساري:</b> {nc+uc+oc} عملية.")
        week_id = now.strftime("%Y-W%W")
        if now.weekday() == 3 and now.hour >= 17 and db["_meta"].get("last_weekly_report") != week_id:
            wk = [v for k, v in db.items() if k != "_meta" and datetime.strptime(v["first_seen"], "%Y-%m-%d") >= now - timedelta(days=7)]
            rw = f"📅 <b>التقرير الأسبوعي (الخميس) - {len(wk)} عملية:</b>{NL}{NL}" if wk else f"📅 <b>التقرير الأسبوعي (الخميس):</b>{NL}لا توجد عمليات مسجلة هذا الأسبوع."
            for info in wk:
                it = f"🔸 <b>العملية:</b> {html.escape(info['proc_name'])}{NL}🏛 <b>الجهة:</b> {html.escape(info['entity'])}{NL}📅 <b>آخر موعد:</b> {html.escape(info['deadline'])}{NL}🔗 <a href='{info['link']}'>عرض التفاصيل</a>{NL}{'-'*18}{NL}"
                if len(rw) + len(it) > 3800: send_tg(rw); rw = ""
                rw += it
            if rw.strip() and send_tg(rw):
                db["_meta"]["last_weekly_report"] = week_id
                save_db_safe(db)
    except Exception as e: send_tg(f"❌ حدث خطأ: {html.escape(str(e))}")
    finally: driver.quit()

if __name__ == "__main__":
    run_scraper()
