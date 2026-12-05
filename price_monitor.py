import requests
import os
import logging
import re
from bs4 import BeautifulSoup

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY") # Added new secret

PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790"
TARGET_PRICE = 130.00  
# =================================================

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def send_telegram_message(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info("✅ Telegram message sent successfully.")
    except Exception as e:
        logging.error(f"❌ Failed to send Telegram message: {e}")

def get_price_via_scraper_api():
    try:
        # Construct the ScraperAPI URL
        # render=true is CRITICAL: It tells their servers to run a headless browser to bypass Cloudflare JS challenges
        payload = {
            'api_key': SCRAPER_API_KEY,
            'url': PRODUCT_PAGE_URL,
            'render': 'true' 
        }
        
        logging.info("🌐 Fetching via ScraperAPI (Residential IP + JS Rendering)...")
        response = requests.get('http://api.scraperapi.com', params=payload, timeout=60)
        
        if response.status_code == 200:
            html_content = response.text
            
            # Check if we actually got the product page or a block page
            if "challenge-platform" in html_content or "captcha" in html_content.lower():
                logging.error("❌ ScraperAPI returned a CAPTCHA page. Try increasing render timeout.")
                return None
                
            # --- MULTI-LAYER EXTRACTION ---
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Method 1: Meta Tag (Shopify Standard)
            meta_tag = soup.find('meta', property='product:price:amount')
            if meta_tag and meta_tag.get('content'):
                price = float(meta_tag['content'])
                logging.info(f"✅ Found price via Meta Tag: ${price}")
                return price
                
            # Method 2: JSON-LD (SEO Standard)
            script_tag = soup.find('script', type='application/ld+json')
            if script_tag:
                import json
                try:
                    data = json.loads(script_tag.string)
                    offers = data.get('offers', {})
                    if isinstance(offers, list):
                        price = float(offers[0].get('price', 0))
                    else:
                        price = float(offers.get('price', 0))
                    if price > 0:
                        logging.info(f"✅ Found price via JSON-LD: ${price}")
                        return price
                except Exception:
                    pass
                    
            # Method 3: Regex Fallback
            match = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html_content)
            if match:
                price = float(match.group(1))
                if price > 10: # Filter out shipping costs
                    logging.info(f"✅ Found price via Regex: ${price}")
                    return price
                    
            logging.error("❌ Could not extract price from HTML. Site structure may have changed.")
            return None
        else:
            logging.error(f"❌ ScraperAPI returned status code: {response.status_code}")
            return None
            
    except Exception as e:
        logging.error(f"❌ ScraperAPI network error: {e}")
        return None

def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        
        current_price = get_price_via_scraper_api()
        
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
            logging.error("❌ CRITICAL: Could not retrieve price.")
            
    except Exception as e:
        logging.error(f"💥 UNEXPECTED CRASH: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
