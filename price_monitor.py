import requests
import os
import logging

# ================= CONFIGURATION =================
# These will be securely loaded from GitHub Secrets
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# JD Sports Singapore JSON endpoint (Shopify's hidden, reliable API)
PRODUCT_JSON_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790.json"
PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790?variant=53638390546743"

# Set your target price here (e.g., 100.00)
TARGET_PRICE = 130.00  
# =================================================

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def send_telegram_message(message: str):
    """Send a message to your Telegram chat."""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info("✅ Telegram message sent successfully.")
    except Exception as e:
        logging.error(f"❌ Failed to send Telegram message: {e}")

def get_jd_sports_price(json_url: str):
    """Fetch the price from JD Sports Singapore using their public JSON API."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        response = requests.get(json_url, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        # Get the price of the first variant (all sizes usually share the base price)
        variants = data.get("product", {}).get("variants", [])
        if not variants:
            logging.warning("⚠️ No variants found in product data.")
            return None
            
        price = float(variants[0].get("price", 0))
        return price
    except requests.exceptions.RequestException as e:
        logging.error(f"❌ Network error while fetching data: {e}")
        return None
    except ValueError as e:
        logging.error(f"❌ Failed to parse JSON data: {e}")
        return None

def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        current_price = get_jd_sports_price(PRODUCT_JSON_URL)
        
        logging.info(f"DEBUG: Raw price value is '{current_price}' (Type: {type(current_price)})")
        logging.info(f"DEBUG: Target price is {TARGET_PRICE} (Type: {type(TARGET_PRICE)})")
        
        if current_price is not None:
            logging.info(f"💰 Current Price: ${current_price:.2f} SGD")
            
            is_below = current_price <= TARGET_PRICE
            logging.info(f"DEBUG: Is {current_price} <= {TARGET_PRICE}? Answer: {is_below}")
            
            if is_below:
                message = (
                    f"🚨 <b>Price Drop Alert!</b>\n\n"
                    f"<b>Product:</b> {PRODUCT_NAME}\n"
                    f"<b>Current Price:</b> ${current_price:.2f} SGD\n"
                    f"<b>Target Price:</b> ${TARGET_PRICE:.2f} SGD\n"
                    f"<b>Link:</b> <a href='{PRODUCT_PAGE_URL}'>View on JD Sports</a>"
                )
                send_telegram_message(message)
            else:
                logging.info(f"ℹ️ Price (${current_price:.2f}) is still above target (${TARGET_PRICE:.2f}). No alert sent.")
        else:
            logging.error("❌ Could not retrieve the price.")
            
    except Exception as e:
        # THIS IS THE KEY FIX: Print the actual crash reason
        logging.error(f"💥 CRASH DETECTED: {e}", exc_info=True)
        raise  # Re-raise so GitHub Actions still marks it as failed

if __name__ == "__main__":
    main()
