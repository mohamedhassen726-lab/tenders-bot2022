from datetime import datetime, timedelta
import json
import os
import re
import time
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import urllib3
from webdriver_manager.chrome import ChromeDriverManager

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==========================================
# بيانات بوت تليجرام الخاص بك
BOT_TOKEN = "9226211428:AAEjU9CbdH8q2TQcYvi84YuVqW8LaKx_35w"
CHAT_ID = "-1005666872879"
# ==========================================

TG_BASE = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
PORTAL_URL = "https://" + "gcs.digitalegypt.gov.eg/Landing/Tenders"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEEN_FILE = os.path.join(BASE_DIR, "seen_tenders.json")

CITIES_LIST = [
    "كفر الشيخ",
    "كفرالشيخ",
    "طنطا",
    "الإسكندرية",
    "الاسكندرية",
    "الاسكندريه",
    "المنصورة",
    "المنصوره",
    "دمنهور",
    "الغربية",
    "الغربيه",
    "البحيرة",
    "البحيره",
    "الدقهلية",
    "الدقهليه",
]

# الكلمات المستبعدة بدقة حسب طلبك
EXCLUDED_WORDS = [
    "تأجير",
    "تاجير",
    "التأجير",
    "التاجير",
    "استئجار",
    "إستئجار",
    "أستئجار",
    "استيجار",
    "إستيجار",
    "استأجار",
    "إستأجار",
    "الاستئجار",
    "الإستئجار",
    "الاستيجار",
    "إيجار",
    "ايجار",
    "أيجار",
    "الإيجار",
    "الايجار",
    "إنشاء",
    "انشاء",
    "أنشاء",
    "الإنشاء",
    "الانشاء",
    "بناء",
    "البناء",
    "ترميم",
    "الترميم",
    "استغلال",
    "إستغلال",
    "أستغلال",
    "الاستغلال",
    "الإستغلال",
    "هدم",
    "الهدم",
    "إزالة",
    "ازالة",
    "أزالة",
    "إزاله",
    "ازاله",
    "أزاله",
    "الإزالة",
    "الازالة",
    "الازاله",
    "الإزاله",
    "مزاد",
    "المزاد",
]

def is_excluded(proc_name):
  words_in_title = re.findall(r"[\w\u0600-\u06FF]+", proc_name)
  for word in words_in_title:
    if word in EXCLUDED_WORDS:
      return True
  return False

def is_recent_or_valid(deadline_str):
  try:
    match = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", deadline_str)
    if match:
      y, m, d = map(int, match.groups())
    else:
      match = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", deadline_str)
      if match:
        d, m, y = map(int, match.groups())
      else:
        return True

    tender_date = datetime(y, m, d)
    limit_date = datetime.now() - timedelta(days=30)
    return tender_date >= limit_date
  except:
    return True
def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                elif isinstance(data, list):
                    today_str = datetime.now().strftime("%Y-%m-%d")
                    return {
                        item: {
                            "first_seen": today_str,
                            "title": "",
                            "entity": "",
                            "deadline": "",
                            "link": "",
                        }
                        for item in data
                    }
        except Exception:
            pass
    return {}


def save_seen(seen_dict):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen_dict, f, ensure_ascii=False, indent=2)


def send_telegram(message):
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(TG_BASE, data=payload, timeout=20, verify=False)
        print("رد تليجرام:", r.text)
    except Exception as e:
        print("خطأ في الإرسال:", e)


chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--window-size=1920,1080")
chrome_options.add_argument(
    "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()), options=chrome_options
)
driver.set_page_load_timeout(30)

try:
    send_telegram("🔎 <b>بداية الفحص الآن... جاري البحث في البوابة</b>")

    seen_tenders = load_seen()
    today_dt = datetime.now()
    today_str = today_dt.strftime("%Y-%m-%d")
    total_new_found = 0
    total_reminders = 0

    for city in CITIES_LIST:
        try:
            driver.get(PORTAL_URL)
            time.sleep(3)

            dropdown = driver.find_element(By.CSS_SELECTOR, ".select2-selection")
            dropdown.click()
            time.sleep(1)

            search_box = driver.find_element(By.CSS_SELECTOR, ".select2-search__field")
            search_box.send_keys(city)
            time.sleep(2)

            selected_any = False
            for _ in range(10):
                try:
                    results = driver.find_elements(
                        By.CSS_SELECTOR, ".select2-results__option"
                    )
                    if not results or "توجد لا" in results[0].text or "لا توجد" in results[0].text:
                        break

                    search_box.send_keys(Keys.ENTER)
                    selected_any = True
                    time.sleep(0.5)

                    dropdown.click()
                    search_box = driver.find_element(
                        By.CSS_SELECTOR, ".select2-search__field"
                    )
                    search_box.send_keys(city)
                    time.sleep(0.8)
                except Exception:
                    break

            if not selected_any:
                continue

            search_btn = driver.find_element(
                By.XPATH, "//button[contains(text(), 'بحث')]"
            )
            search_btn.click()
            time.sleep(4)

            rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
            report = f"📍 <b>مناقصات مطابقة ({city}):</b>\n\n"
            count = 0

            for row in rows:
                cols = row.find_elements(By.TAG_NAME, "td")
                if len(cols) >= 6:
                    proc_name = cols[1].text.strip()
                    entity = cols[2].text.strip()
                    deadline = cols[4].text.strip()

                    if is_excluded(proc_name):
                        continue

                    if not is_recent_or_valid(deadline):
                        continue

                    links = cols[6].find_elements(By.TAG_NAME, "a")
                    link = links[0].get_attribute("href") if links else PORTAL_URL

                    unique_id = f"{proc_name}|{entity}|{deadline}"

                    if unique_id not in seen_tenders:
                        seen_tenders[unique_id] = {
                            "first_seen": today_str,
                            "title": proc_name,
                            "entity": entity,
                            "deadline": deadline,
                            "link": link,
                            "city": city,
                        }
                        badge = "🆕 <b>جديد اليوم</b>"
                        total_new_found += 1
                    else:
                        first_seen_str = seen_tenders[unique_id].get(
                            "first_seen", today_str
                        )
                        first_dt = datetime.strptime(first_seen_str, "%Y-%m-%d")
                        days_passed = (today_dt - first_dt).days

                        if days_passed == 0:
                            badge = "🆕 <b>جديد اليوم (فحص المساء)</b>"
                        elif 1 <= days_passed <= 5:
                            badge = f"🔔 <b>تذكير (منذ {days_passed} أيام)</b>"
                            total_reminders += 1
                        else:
                            continue

                    item = (
                        f"{badge}\n"
                        f"🔹 <b>العملية:</b> {proc_name}\n"
                        f"🏛 <b>الجهة:</b> {entity}\n"
                        f"📅 <b>آخر موعد:</b> {deadline}\n"
                        f"🔗 <a href='{link}'>عرض التفاصيل</a>\n"
                        f"{'-'*20}\n"
                    )

                    if len(report) + len(item) > 3800:
                        send_telegram(report)
                        report = ""
                    report += item
                    count += 1

            if count > 0:
                send_telegram(report)

        except Exception:
            continue

    save_seen(seen_tenders)

    # تقرير أسبوعي كل يوم خميس في الفترة المسائية
    if today_dt.weekday() == 3 and today_dt.hour >= 17:
        weekly_items = []
        for uid, info in seen_tenders.items():
            f_dt = datetime.strptime(info.get("first_seen", today_str), "%Y-%m-%d")
            if (today_dt - f_dt).days <= 7:
                weekly_items.append(
                    f"📌 <b>{info.get('title')}</b>\n"
                    f"🏛 {info.get('entity')} | 📅 ينتهي: {info.get('deadline')}\n"
                    f"🔗 <a href='{info.get('link')}'>الرابط</a>\n"
                )
        if weekly_items:
            weekly_msg = f"📊 <b>ملخص مناقصات الأسبوع (الخميس) - الإجمالي: {len(weekly_items)}</b>\n\n"
            for w_item in weekly_items:
                if len(weekly_msg) + len(w_item) > 3800:
                    send_telegram(weekly_msg)
                    weekly_msg = ""
                weekly_msg += w_item + "\n"
            if weekly_msg:
                send_telegram(weekly_msg)

    send_telegram(
        f"✅ <b>انتهى الفحص!</b>\n"
        f"🆕 عمليات جديدة اليوم: <b>{total_new_found}</b>\n"
        f"🔔 تذكيرات (آخر 5 أيام): <b>{total_reminders}</b>"
    )

except Exception as e:
    send_telegram(f"❌ حدث خطأ أثناء الفحص التلقائي: {e}")

finally:
    driver.quit()
