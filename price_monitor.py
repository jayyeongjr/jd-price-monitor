import requests
import os
import logging
import re

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

PRODUCT_JSON_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790.json"
PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790?variant=53638390546743"
TARGET_VARIANT_ID = 53638390546743 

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

def get_jd_sports_price(json_url: str):
    # ✅ REALISTIC BROWSER HEADERS TO BYPASS 403 BLOCKS
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/json,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,sg;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Cache-Control": "max-age=0",
        "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Upgrade-Insecure-Requests": "1"
    }
    
    try:
        logging.info("🌐 Fetching product data...")
        response = requests.get(json_url, headers=headers, timeout=20)
        
        # If JSON endpoint is blocked (403), try scraping the HTML page as fallback
        if response.status_code == 403:
            logging.warning("⚠️ JSON API blocked (403). Attempting HTML fallback...")
            html_response = requests.get(PRODUCT_PAGE_URL.split('?')[0], headers=headers, timeout=20)
            html_response.raise_for_status()
            
            # Simple regex to find price in HTML (Shopify usually embeds it in a script tag)
            price_match = re.search(r'"price":\s*"([\d.]+)"', html_response.text)
            if price_match:
                price = float(price_match.group(1))
                logging.info(f"🎯 Found price via HTML fallback: ${price}")
                return price
            else:
                logging.error("❌ Could not find price in HTML either.")
                return None
                
        response.raise_for_status()
        data = response.json()
        
        variants = data.get("product", {}).get("variants", [])
        if not variants:
            logging.error("❌ No variants found in product JSON.")
            return None
            
        target_variant = next((v for v in variants if v["id"] == TARGET_VARIANT_ID), None)
        
        if target_variant:
            price = float(target_variant["price"])
            logging.info(f"🎯 Matched variant ID: {TARGET_VARIANT_ID} | Price: ${price}")
            return price
        else:
            logging.warning(f"⚠️ Variant {TARGET_VARIANT_ID} not found. Falling back to first variant.")
            return float(variants[0]["price"])
            
    except requests.exceptions.RequestException as e:
        logging.error(f"❌ Network error: {e}")
        return None
    except (ValueError, KeyError) as e:
        logging.error(f"❌ Data parsing error: {e}")
        return None

def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        current_price = get_jd_sports_price(PRODUCT_JSON_URL)
        
        if current_price is not None:
            logging.info(f"💰 Current Price: ${current_price:.2f} (Type: {type(current_price).__name__})")
            logging.info(f"🎯 Target Price: ${TARGET_PRICE:.2f} (Type: {type(TARGET_PRICE).__name__})")
            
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
            logging.error("❌ Could not retrieve price.")
            
    except Exception as e:
        logging.error(f"💥 UNEXPECTED CRASH: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
