import os
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BOT_TOKEN = "9226211428:AAEjU9CbdH8q2TQcYvi84YuVqW8LaKx_35w"
CHAT_ID = "@tenders_portal_eg_MH"
PORTAL_URL = "https://etenders.gov.eg"
DB_FILE = "seen_tenders.json"

def send_tg(msg):
    if not BOT_TOKEN or not CHAT_ID:
        return
    try:
        url = "https://" + "api.telegram.org/" + "bot" + str(BOT_TOKEN) + "/sendMessage"
        data = urllib.parse.urlencode({
            "chat_id": CHAT_ID,
            "text": msg,
            "parse_mode": "HTML"
        }).encode("utf-8")
        urllib.request.urlopen(url, data=data, timeout=30)
    except Exception as e:
        print("TG Error:", e)

def run_bot():
    opts = Options()
    opts.page_load_strategy = "eager"
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-extensions")
    opts.add_argument("--blink-settings=imagesEnabled=false")
    opts.add_argument("--window-size=1280,800")
    opts.binary_location = "/data/data/com.termux/files/usr/bin/chromium-browser"

    service = Service(executable_path="/data/data/com.termux/files/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_page_load_timeout(3600)
    driver.command_executor.set_timeout(3600)

    try:
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        t_lbl = "صباحاً" if now.hour < 12 else "مساءً"
        send_tg(f"🚀 <b>بدء فحص البوابة من الموبايل ({today} {t_lbl})...</b>")

        db = json.load(open(DB_FILE, "r", encoding="utf-8")) if os.path.exists(DB_FILE) else {}

        driver.get(PORTAL_URL)
        time.sleep(10)

        try:
            btn = WebDriverWait(driver, 45).until(
                EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'بحث')]"))
            )
            driver.execute_script("arguments[0].click();", btn)
            time.sleep(10)
        except Exception:
            pass

        rows = driver.find_elements(By.XPATH, "//table//tbody//tr")
        new_count = 0
        for row in rows:
            txt = row.text.strip()
            if not txt or len(txt) < 20:
                continue
            tid = str(abs(hash(txt)))
            if tid not in db:
                db[tid] = {"date": today, "text": txt}
                new_count += 1
                send_tg(f"📌 <b>مناقصة جديدة:</b>\n{txt[:3500]}")
                time.sleep(1.5)

        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)

        send_tg(f"✅ <b>اكتمل الفحص بنجاح.</b> مناقصات جديدة: {new_count}")
        print(f"Done! New tenders: {new_count}")

    except Exception as e:
        err = str(e).replace("<", "").replace(">", "")[:200]
        send_tg(f"⚠️ تعذر إكمال الفحص بسبب بطء البوابة:\n{err}")
        print("Error:", err)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

if __name__ == "__main__":
    run_bot()
