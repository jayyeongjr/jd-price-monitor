import requests
import os
import logging
import re
import json
import time
from duckduckgo_search import DDGS

# ================= CONFIGURATION =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

PRODUCT_NAME = "Puma Speedcat Ballet Lace Tiramisu Pack Women's"
PRODUCT_PAGE_URL = "https://www.jdsports.com.sg/products/speedcat-ballet-womens-122249790?variant=53638390546743"
# Using the specific product ID in the search query ensures high precision
SEARCH_QUERY = 'site:jdsports.com.sg "122249790" price' 
TARGET_PRICE = 130.00  

# Free proxy to bypass cloud IP blocks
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

# ==========================================
# METHOD 1: DUCKDUCKGO SEARCH (Primary)
# ==========================================
def get_price_via_ddg():
    try:
        logging.info("🔍 [Method 1] Searching via DuckDuckGo...")
        with DDGS() as ddgs:
            results = list(ddgs.text(SEARCH_QUERY, max_results=5))
            
        if not results:
            logging.warning("⚠️ [Method 1] No search results found.")
            return None
            
        # Combine text from all results to search for the price
        combined_text = " ".join([f"{r.get('title', '')} {r.get('body', '')}" for r in results])
        
        # Regex to catch $129.00, S$129, or SGD 129.00
        price_match = re.search(r'(?:S?\$|SGD\s?)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', combined_text)
        
        if price_match:
            price = float(price_match.group(1).replace(',', ''))
            logging.info(f"✅ [Method 1] Found price via DuckDuckGo: ${price}")
            return price
        else:
            logging.warning("⚠️ [Method 1] Could not extract price from search snippets.")
            return None
            
    except Exception as e:
        logging.error(f"❌ [Method 1] DuckDuckGo error: {e}")
        return None

# ==========================================
# METHOD 2: ALLORIGINS PROXY (Fallback)
# ==========================================
def get_price_via_proxy():
    try:
        logging.info("🌐 [Method 2] Fetching via AllOrigins proxy...")
        encoded_url = requests.utils.quote(PRODUCT_PAGE_URL.split('?')[0])
        response = requests.get(f"{PROXY_URL}{encoded_url}", timeout=30)
        response.raise_for_status()
        
        html_content = response.json().get("contents", "")
        if not html_content:
            logging.error("❌ [Method 2] Proxy returned empty content.")
            return None
            
        # --- RESILIENCE LAYER: Check 3 different structures ---
        
        # 1. Check JSON-LD (Standard for SEO, rarely changes)
        ld_match = re.search(r'<script\s+type="application/ld\+json">(.*?)</script>', html_content, re.DOTALL)
        if ld_match:
            try:
                ld_data = json.loads(ld_match.group(1))
                # Handle both single offers and array of offers
                offers = ld_data.get('offers', {})
                if isinstance(offers, list):
                    price = float(offers[0].get('price', 0))
                else:
                    price = float(offers.get('price', 0))
                if price > 0:
                    logging.info(f"✅ [Method 2] Found price via JSON-LD: ${price}")
                    return price
            except Exception:
                pass # JSON-LD failed, move to next check

        # 2. Check Shopify Meta Tags (Very stable)
        meta_match = re.search(r'<meta\s+property="product:price:amount"\s+content="([\d.]+)"', html_content)
        if meta_match:
            price = float(meta_match.group(1))
            logging.info(f"✅ [Method 2] Found price via Meta Tag: ${price}")
            return price

        # 3. Broad Regex Fallback (If JD changes everything else)
        broad_match = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html_content)
        if broad_match:
            price = float(broad_match.group(1))
            # Filter out obvious false positives like shipping costs (usually < 10)
            if price > 10: 
                logging.warning(f"⚠️ [Method 2] Found price via Broad Regex (unverified): ${price}")
                return price

        logging.error("❌ [Method 2] All extraction methods failed. JD may have changed site structure.")
        return None

    except Exception as e:
        logging.error(f"❌ [Method 2] Proxy network error: {e}")
        return None

# ==========================================
# MAIN LOGIC
# ==========================================
def main():
    try:
        logging.info(f"🔍 Checking price for: {PRODUCT_NAME}")
        
        # Try Primary Method
        current_price = get_price_via_ddg()
        
        # If Primary fails, try Fallback
        if current_price is None:
            logging.warning("⚠️ Primary method failed. Switching to fallback...")
            time.sleep(2) # Be polite to the proxy server
            current_price = get_price_via_proxy()
        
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
            logging.error("❌ CRITICAL: Could not retrieve price from any source.")
            
    except Exception as e:
        logging.error(f"💥 UNEXPECTED CRASH: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    main()
