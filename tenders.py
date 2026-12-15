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
CHAT_ID = "8256365721"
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
        return set(json.load(f))
    except:
      return set()
  return set()

def save_seen(seen_set):
  with open(SEEN_FILE, "w", encoding="utf-8") as f:
    json.dump(list(seen_set), f, ensure_ascii=False, indent=2)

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

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()), options=chrome_options
)


try:
  # إشعار بداية الفحص
  send_telegram("🔍 <b>بداية الفحص الآن... جاري البحث في البوابة</b>")

  seen_tenders = load_seen()
  total_new_found = 0

  for city in CITIES_LIST:
    try:
      driver.get(PORTAL_URL)
      time.sleep(5)

      dropdown = driver.find_element(By.CSS_SELECTOR, ".select2-selection")
      dropdown.click()
      time.sleep(1)

      search_box = driver.find_element(By.CSS_SELECTOR, ".select2-search__field")
      search_box.send_keys(city)
      time.sleep(2.5)

      selected_any = False
      for _ in range(15):
        try:
          results = driver.find_elements(
              By.CSS_SELECTOR, ".select2-results__option"
          )
          if not results or "لا توجد" in results[0].text:
            break

          search_box.send_keys(Keys.ENTER)
          selected_any = True
          time.sleep(0.5)

          dropdown.click()
          search_box = driver.find_element(
              By.CSS_SELECTOR, ".select2-search__field"
          )
          search_box.send_keys(city)
          time.sleep(1)
        except:
          break

      if not selected_any:
        continue

      search_btn = driver.find_element(
          By.XPATH, "//button[contains(text(), 'بحث')]"
      )
      search_btn.click()
      time.sleep(5)

      rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
      report = f"📋 <b>مناقصات جديدة مطابقة ({city}):</b>\n\n"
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

          unique_id = f"{proc_name}|{entity}|{deadline}"
          if unique_id in seen_tenders:
            continue

          seen_tenders.add(unique_id)

          links = cols[6].find_elements(By.TAG_NAME, "a")
          link = links[0].get_attribute("href") if links else PORTAL_URL

          item = (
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
        total_new_found += count

    except Exception:
      continue

  save_seen(seen_tenders)

  # إشعار نهاية الفحص دائماً
  send_telegram(
      "✅ <b>انتهى الفحص!</b>\nتم العثور على"
      f" <b>{total_new_found}</b> عملية جديدة مطابقة لشروطك."
  )

except Exception as e:
  send_telegram(f"❌ حدث خطأ أثناء الفحص التلقائي: {e}")

finally:
  driver.quit()
