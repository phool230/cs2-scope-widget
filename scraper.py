import json
import os
import re
import sys
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

URL = "https://app.scope.gg/progress/1536725112"
OUTPUT_FILE = "stats.json"

DEFAULT_STATS = {
    "player": "†么 Zero 么†",
    "premier_rating": "---",
    "winrate": "60.0%",
    "kd": "1.58",
    "hltv": "1.45",
    "hs": "22.99%",
    "accuracy": "37.26%",
    "utility_dmg": "146.9",
    "open_kills": "10%",
    "flash_sec": "2.65",
    "updated_at": "",
}


def load_existing():
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_STATS.copy()


def extract(pattern, text, fallback, suffix=""):
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if match:
        val = match.group(1).strip()
        if suffix and not val.endswith(suffix):
            val += suffix
        return val
    return fallback


def main():
    stats = load_existing()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 1400},
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        page = context.new_page()

        resp = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        print("HTTP status:", resp.status if resp else "sin respuesta")

        found = False
        body_text = ""
        for _ in range(15):
            page.wait_for_timeout(2000)
            body_text = page.inner_text("body")
            if "Winrate" in body_text or "HLTV Rating" in body_text:
                found = True
                break

        title = page.title()
        current_url = page.url
        browser.close()

    print("Titulo:", title)
    print("URL final:", current_url)

    if not found:
        print("--- CONTENIDO DETECTADO ---")
        print(body_text[:600])
        sys.exit(1)

    stats["winrate"] = extract(
        r"(\d+(?:\.\d+)?)%[^\nA-Za-z]*\n?\s*(?:[\d.]+%?\s*)?Winrate",
        body_text,
        stats["winrate"],
        "%",
    )
    stats["kd"] = extract(
        r"(\d+\.\d+)[^\nA-Za-z]*\n?\s*(?:\d+\.\d+\s*)?K/D",
        body_text,
        stats["kd"],
    )
    stats["hltv"] = extract(
        r"HLTV Rating[^\n]*\n\s*(\d+\.\d+)", body_text, stats["hltv"]
    )
    stats["hs"] = extract(
        r"Headshots\s*\[%\]\s*(\d+(?:\.\d+)?)", body_text, stats["hs"], "%"
    )
    stats["accuracy"] = extract(
        r"Accuracy\s*\[%\]\s*(\d+(?:\.\d+)?)", body_text, stats["accuracy"], "%"
    )
    stats["utility_dmg"] = extract(
        r"Utility damage\s*(\d+(?:\.\d+)?)", body_text, stats["utility_dmg"]
    )
    stats["open_kills"] = extract(
        r"Open kills\s*\[%\]\s*(\d+(?:\.\d+)?)", body_text, stats["open_kills"], "%"
    )
    stats["flash_sec"] = extract(
        r"Flash duration\s*\[Sec\]\s*(\d+(?:\.\d+)?)", body_text, stats["flash_sec"]
    )

    premier = re.search(r"(?:Premier|Zero[^\n]*\n)\s*(\d{1,2}[,\s]\d{3})", body_text)
    if premier:
        stats["premier_rating"] = premier.group(1).replace(" ", ",")

    stats["updated_at"] = datetime.now(timezone.utc).strftime("%d/%m %H:%M UTC")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print("Stats guardados:", json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
