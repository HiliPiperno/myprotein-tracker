import re
import requests
from playwright.sync_api import sync_playwright

# הגדרות
PRODUCT_URL = "https://www.myprotein.co.il/p/sports-nutrition/crispy-protein-wafer/10961185/?variation=10961187"
NTFY_TOPIC = "hili-crispy-wafer-myprotein"
PRICE_THRESHOLD = 60.0


def get_basket_price(url: str) -> float | None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)

        for popup_text in ["Accept All", "Accept", "Close", "×"]:
            btn = page.get_by_role("button", name=re.compile(popup_text, re.I)).first
            if btn.count() > 0 and btn.is_visible():
                try:
                    btn.click(timeout=2000)
                    page.wait_for_timeout(500)
                except Exception:
                    pass

        add_btn = page.locator(
            'button:has-text("Add to Basket"), '
            'button:has-text("Add to Bag"), '
            'button:has-text("הוסף לסל"), '
            '[data-testid="addToBasketButton"]'
        ).first

        if add_btn.count() == 0:
            browser.close()
            print("לא מצאתי את כפתור ההוספה לסל.")
            return None

        add_btn.click()
        page.wait_for_timeout(3000)

        page.goto("https://www.myprotein.co.il/my.basket", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(4000)

        body_text = page.inner_text("body")
        candidates = []
        for line in body_text.splitlines():
            line_clean = line.strip()
            if "₪" in line_clean:
                line_lower = line_clean.lower()
                if any(word in line_lower for word in ["save", "was", "free", "delivery", "shipping", "חיסכון", "משלוח"]):
                    continue
                match = re.search(r"(\d+(?:\.\d{1,2})?)\s*₪|₪\s*(\d+(?:\.\d{1,2})?)", line_clean)
                if match:
                    val = float(match.group(1) or match.group(2))
                    if val > 10:
                        candidates.append(val)

        browser.close()
        return candidates[0] if candidates else None


def send_ntfy_alert(price: float):
    message = f"ה-Crispy Protein Wafer ירד בסל ל-{price:.2f} ש\"ח ב-Myprotein (כולל ההנחות האוטומטיות)!"
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={
            "Title": "ירידת מחיר בסל: Crispy Protein Wafer".encode("utf-8"),
            "Priority": "high",
            "Tags": "chocolate_bar,money_with_wings",
            "Click": PRODUCT_URL,
        },
        timeout=10,
    )


def main():
    price = get_basket_price(PRODUCT_URL)
    if price is None:
        print("לא הצלחתי לשלוף מחיר מהסל.")
        return

    print(f"המחיר האמיתי בסל (אחרי הנחות): {price:.2f} ש\"ח")
    if price < PRICE_THRESHOLD:
        send_ntfy_alert(price)
        print("התראה נשלחה ל-ntfy!")
    else:
        print(f"המחיר בסל עדיין {PRICE_THRESHOLD:.0f} ש\"ח ומעלה – לא נשלחה התראה.")


if __name__ == "__main__":
    main()