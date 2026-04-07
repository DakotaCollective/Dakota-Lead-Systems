from urllib.parse import quote
import asyncio


async def safe_text(locator):
    try:
        if await locator.count() > 0:
            return (await locator.first.text_content()) or None
    except:
        return None
    return None

async def extract_phone(card):
    selectors = [
        "div.phones",
        "span.phone",
        "p.phone",
        "a.phone",
    ]

    for sel in selectors:
        try:
            locator = card.locator(sel)
            if await locator.count() > 0:
                text = await locator.first.text_content()
                if text and len(text.strip()) > 6:
                    return text.strip()
        except:
            continue

    return None



async def scrape_yellowpages(page, query, location, max_results=50):
    results = []

    for page_num in range(1, 4):  # 3 sayfa
        url = f"https://www.yellowpages.com/search?search_terms={quote(query)}&geo_location_terms={quote(location)}&page={page_num}"

        print(f"\n🌐 YP URL: {url}")

        try:
            await page.goto(url, timeout=60000)
            await page.wait_for_timeout(2500)

            cards = await page.locator("div.result").all()
            print(f"📦 YP Kart: {len(cards)}")

            for card in cards:
                try:
                    name = await safe_text(card.locator("a.business-name"))
                    phone = await extract_phone(card)
                    address = await safe_text(card.locator("div.street-address"))
                    if not name:
                        continue
                    if not phone:
                        raw = await card.inner_text()
                        print("❌ PHONE YOK:", raw[:120])
                        continue
                    website = None
                    try:
                        if await card.locator("a.track-visit-website").count() > 0:
                            website = await card.locator("a.track-visit-website").first.get_attribute("href")
                    except:
                        website = None

                    item = {
                        "name": (name or "").strip(),
                        "phone": (phone or "").strip(),
                        "address": (address or "").strip(),
                        "website": website,
                        "email": None,
                        "city": location,
                        "country": None,
                        "rating": 0,
                        "reviews": 0,
                        "instagram": None,
                        "source": "yellowpages",
                        "url": url
                    }

                    print("✔ YP:", item["name"])

                    results.append(item)

                    if len(results) >= max_results:
                        return results

                except Exception as e:
                    print("❌ YP CARD ERROR:", e)

        except Exception as e:
            print("❌ YP PAGE ERROR:", e)

    return results