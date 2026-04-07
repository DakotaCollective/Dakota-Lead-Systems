import asyncio

from browser import start_browser, close_browser
from config import (
    SEARCH_QUERIES,
    MAX_LEADS,
    TARGET_LEADS,
)
from dedupe import dedupe
from scraper import run_scraper
from storage import save_leads
import config
import os

print("🔥 AKTİF CONFIG:", os.path.abspath(config.__file__))


async def main():
    print("=== SYSTEM START ===")
    print("Queries:", SEARCH_QUERIES)
    print("Max leads:", MAX_LEADS)

    # 🔥 BROWSER BAŞLAT (EN ÖNEMLİ)
    pw, browser, context, page = await start_browser()

    print("\n[1] Proxy test ediliyor...")
    await page.goto("https://api.ipify.org", timeout=30000)
    ip = await page.text_content("body")
    print("Aktif IP:", ip)

    print("\n[2] Scraping başlıyor...")

    leads = []
    try:
        # 🔥 context gönderiyoruz (ASYNC FIX)
        leads = await run_scraper(page, context, SEARCH_QUERIES, TARGET_LEADS)

        print("\n[3] Dedupe...")
        leads = dedupe(leads)

        print("\n=== SONUÇ ===")
        print("Toplam temiz lead:", len(leads))

        if leads:
            print("\nİlk lead:")
            print(leads[0])

        print("\n[4] Excel kaydı...")
        save_leads(leads)

        input("\nKontrol et ve ENTER bas...")

    except KeyboardInterrupt:
        print("\n⛔ CTRL+C basıldı")

        if leads:
            print("\n[CTRL+C] Toplanan veriler kaydediliyor...")
            save_leads(leads)
            print("💾 Veri kaydedildi")
        else:
            print("⚠️ Kaydedilecek veri yok")

    except Exception as e:
        print("\n❌ HATA:", e)

    finally:
        print("\n[5] Sistem kapatılıyor...")
        await close_browser(pw, browser)
        print("=== SYSTEM END ===")


if __name__ == "__main__":
    asyncio.run(main())