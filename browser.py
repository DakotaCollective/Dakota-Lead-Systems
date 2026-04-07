import requests
from playwright.async_api import async_playwright

ADSPOWER_API = "http://local.adspower.net:50325"
PROFILE_ID = "k1b46hfs"
API_KEY = "2e2fd1fd7ca639dc7b1d921969eba46f0088b9bc08118791"


async def start_browser():
    print("AdsPower başlatılıyor...")

    res = requests.get(
        f"{ADSPOWER_API}/api/v1/browser/start",
        params={
            "user_id": PROFILE_ID
        },
        headers={
            "Authorization": f"Bearer {API_KEY}"
        }
    ).json()
    print("DEBUG RESPONSE:", res)

    if res["code"] != 0:
        raise Exception(f"AdsPower error: {res}")

    ws = res["data"]["ws"]["puppeteer"]

    pw = await async_playwright().start()

    browser = await pw.chromium.connect_over_cdp(ws)

    context = browser.contexts[0]
    page = context.pages[0] if context.pages else await context.new_page()

    print("✅ AdsPower bağlandı")

    return pw, browser, context, page


async def close_browser(pw, browser):
    print("Browser kapatılıyor...")

    try:
        await browser.close()
    except Exception as e:
        print("Browser close error:", e)

    try:
        await pw.stop()
    except Exception as e:
        print("Playwright stop error:", e)