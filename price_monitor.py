import requests
import os
import logging
import json

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY")

PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
# ✅ THE MAGIC JSON ENDPOINT
PRODUCT_JSON_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790.json"
TARGET_VARIANT_ID = 53638390546743 # From your original URL
TARGET_PRICE = 130.00  
# =================================================

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def send_telegram_message(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info("✅ Telegram message sent successfully.")
    except Exception as e:
        logging.error(f"❌ Failed to send Telegram message: {e}")

def get_price_via_scraper_api():
    try:
        # ✅ NO 'render=true' needed for JSON! This fixes the 404 error.
        payload = {
            'api_key': SCRAPER_API_KEY,
            'url': PRODUCT_JSON_URL
        }
        
        logging.info("🌐 Fetching Shopify JSON structure via ScraperAPI...")
        response = requests.get('http://api.scraperapi.com', params=payload, timeout=30)
        
        if response.status_code == 200:
            # Parse the pure JSON data structure
            data = response.json()
            
            # Navigate Shopify's guaranteed JSON structure
            product_data = data.get('product', {})
            variants = product_data.get('variants', [])
            
            if not variants:
                logging.error("❌ No variants found in JSON structure.")
                return None
                
            # Find the exact price for your specific size/variant
            target_variant = next((v for v in variants if v.get('id') == TARGET_VARIANT_ID), None)
            
            if target_variant:
                price = float(target_variant.get('price', 0))
                logging.info(f"✅ Successfully extracted price from JSON for Variant ID {TARGET_VARIANT_ID}: ${price}")
                return price
            else:
                # Fallback to first variant if ID doesn't match
                price = float(variants[0].get('price', 0))
                logging.warning(f"⚠️ Target variant not found. Using first variant price: ${price}")
                return price
        else:
            logging.error(f"❌ ScraperAPI returned status code: {response.status_code}")
            return None
            
    except json.JSONDecodeError:
        logging.error("❌ Failed to parse JSON. ScraperAPI might have returned an HTML error page.")
        return None
    except Exception as e:
        logging.error(f"❌ Network error: {e}")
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
                    f"<b>Link:</b> <a href='https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790?variant={TARGET_VARIANT_ID}'>View on JD Sports</a>"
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
