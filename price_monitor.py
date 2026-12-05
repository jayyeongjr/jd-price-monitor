import requests
import os
import logging
import re
import json
import time

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790?variant=53638390546743"
# The hidden Shopify JSON endpoint
PRODUCT_JSON_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790.json"
TARGET_PRICE = 130.00  

PROXY_URL = "https://api.allorigins.win/get?url="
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

def get_price_via_proxy():
    try:
        # --- ATTEMPT 1: Proxy the JSON API (Most Reliable) ---
        logging.info("🌐 [Attempt 1] Fetching JSON API via AllOrigins proxy...")
        encoded_json_url = requests.utils.quote(PRODUCT_JSON_URL)
        response = requests.get(f"{PROXY_URL}{encoded_json_url}", timeout=30)
        response.raise_for_status()
        
        proxy_data = response.json()
        content = proxy_data.get("contents", "")
        
        # Try to parse as JSON
        try:
            product_data = json.loads(content)
            if "product" in product_data:
                variants = product_data["product"].get("variants", [])
                if variants:
                    price = float(variants[0]["price"])
                    logging.info(f"✅ [Attempt 1] Success! Found price via JSON API: ${price}")
                    return price
        except json.JSONDecodeError:
            logging.warning("⚠️ [Attempt 1] JSON parse failed. Content might be HTML (CAPTCHA?).")

        # --- ATTEMPT 2: Proxy the HTML Page (Fallback) ---
        logging.info("🌐 [Attempt 2] Fetching HTML page via AllOrigins proxy...")
        encoded_html_url = requests.utils.quote(PRODUCT_PAGE_URL.split('?')[0])
        html_response = requests.get(f"{PROXY_URL}{encoded_html_url}", timeout=30)
        html_response.raise_for_status()
        
        html_content = html_response.json().get("contents", "")
        
        # Check for CAPTCHA/Block page
        if "challenge-platform" in html_content or "captcha" in html_content.lower():
            logging.error("❌ [Attempt 2] Blocked by CAPTCHA/WAF. AllOrigins IP is blacklisted.")
            # DEBUG: Print what we got to confirm
            logging.info(f"DEBUG HTML HEAD: {html_content[:300]}")
            return None

        # Extract price using multiple patterns
        # Pattern 1: Meta tag
        meta_match = re.search(r'<meta\s+property="product:price:amount"\s+content="([\d.]+)"', html_content)
        if meta_match:
            price = float(meta_match.group(1))
            logging.info(f"✅ [Attempt 2] Found price via Meta Tag: ${price}")
            return price

        # Pattern 2: Broad regex for "price": "129.00"
        broad_match = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html_content)
        if broad_match:
            price = float(broad_match.group(1))
            if price > 10: # Filter out shipping costs
                logging.info(f"✅ [Attempt 2] Found price via Broad Regex: ${price}")
                return price

        # If all extraction fails, print debug info
        logging.error("❌ [Attempt 2] All extraction methods failed.")
        logging.info(f"DEBUG HTML HEAD: {html_content[:500]}")
        return None

    except Exception as e:
        logging.error(f"❌ Proxy network error: {e}")
        return None

def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        
        current_price = get_price_via_proxy()
        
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
            logging.error("❌ CRITICAL: Could not retrieve price from any source.")
            
    except Exception as e:
        logging.error(f"💥 UNEXPECTED CRASH: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
