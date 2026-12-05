import os
import logging
import re
import json
import time
import cloudscraper
from bs4 import BeautifulSoup

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790"
PRODUCT_JSON_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790.json"
TARGET_PRICE = 130.00  

# Fallback proxies if direct scraping fails
PROXY_1 = "https://api.allorigins.win/get?url="
PROXY_2 = "https://corsproxy.io/?url=" 
# =================================================

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def send_telegram_message(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        response = cloudscraper.create_scraper().post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info("✅ Telegram message sent successfully.")
    except Exception as e:
        logging.error(f"❌ Failed to send Telegram message: {e}")

def extract_price_from_html(html_content):
    """Multi-layer extraction to handle site structure changes."""
    if not html_content or "challenge-platform" in html_content:
        return None
        
    # 1. Meta Tag (Most stable for Shopify)
    meta_match = re.search(r'<meta\s+property="product:price:amount"\s+content="([\d.]+)"', html_content)
    if meta_match:
        return float(meta_match.group(1))

    # 2. JSON-LD (Standard for SEO)
    ld_match = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html_content)
    if ld_match:
        price = float(ld_match.group(1))
        if price > 10: # Filter out shipping fees
            return price
            
    return None

def fetch_price(url, use_proxy=False, proxy_url=""):
    """Fetches price using cloudscraper to mimic human behavior."""
    # Create a scraper that mimics Chrome on Windows
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'chrome',
            'platform': 'windows',
            'desktop': True
        }
    )
    
    target_url = f"{proxy_url}{requests.utils.quote(url)}" if use_proxy else url
    
    try:
        logging.info(f"🌐 Fetching: {'via Proxy' if use_proxy else 'Directly'}...")
        response = scraper.get(target_url, timeout=30)
        
        if response.status_code == 403 or "challenge-platform" in response.text:
            logging.warning("⚠️ Blocked by Cloudflare CAPTCHA.")
            return None
            
        # If using AllOrigins, the HTML is inside a JSON wrapper
        if "allorigins" in proxy_url:
            try:
                html_content = response.json().get("contents", "")
            except:
                html_content = response.text
        else:
            html_content = response.text
            
        price = extract_price_from_html(html_content)
        if price:
            logging.info(f"✅ Success! Found price: ${price}")
        return price
        
    except Exception as e:
        logging.error(f"❌ Fetch error: {e}")
        return None

def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        current_price = None
        
        # Strategy 1: Direct Request (Human-like via cloudscraper)
        current_price = fetch_price(PRODUCT_PAGE_URL)
        
        # Strategy 2: Proxy 1 (If direct fails)
        if not current_price:
            logging.warning("⚠️ Direct failed. Trying Proxy 1...")
            time.sleep(2)
            current_price = fetch_price(PRODUCT_PAGE_URL, use_proxy=True, proxy_url=PROXY_1)
            
        # Strategy 3: Proxy 2 (Last resort)
        if not current_price:
            logging.warning("⚠️ Proxy 1 failed. Trying Proxy 2...")
            time.sleep(2)
            current_price = fetch_price(PRODUCT_PAGE_URL, use_proxy=True, proxy_url=PROXY_2)

        # Final Evaluation
        if current_price is not None:
            logging.info(f"💰 Final Price: ${current_price:.2f} | Target: ${TARGET_PRICE:.2f}")
            
            if current_price <= TARGET_PRICE:
                logging.info("✅ PRICE DROP DETECTED! Sending alert...")
                message = (
                    f"🚨 <b>Price Drop Alert!</b>\n\n"
                    f"<b>Product:</b> {PRODUCT_NAME}\n"
                    f"<b>Current Price:</b> ${current_price:.2f} SGD\n"
                    f"<b>Target Price:</b> ${TARGET_PRICE:.2f} SGD\n"
                    f"<b>Link:</b> <a href='{PRODUCT_PAGE_URL}'>View on JD Sports</a>"
                )
                send_telegram_message(message)
            else:
                logging.info(f"ℹ️ Price (${current_price:.2f}) > Target (${TARGET_PRICE:.2f}). No alert sent.")
        else:
            logging.error("❌ CRITICAL: Could not retrieve price. Cloudflare is blocking all attempts.")
            
    except Exception as e:
        logging.error(f"💥 UNEXPECTED CRASH: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    # Need to import requests here for the quote function used in fetch_price
    import requests
    main()
