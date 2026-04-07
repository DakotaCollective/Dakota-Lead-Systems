import re
import random
from urllib.parse import quote
from playwright.async_api import Locator
from async_worker import deep_email_hunt_google
import asyncio
from async_worker import enrich_from_website_async
import asyncio
from helpers import extract_emails
from config import (
    FILTERS,
    ENRICH_FROM_WEBSITE,
    USE_BIZ_SCORE_FILTER,
    BIZ_SCORE_MIN,
    USE_INTENT_OVERRIDE,
    MAX_QUERY_EXPANSION,
    INTENT_OVERRIDE_MIN,
    ALLOW_DUPLICATES,
    PLACE_PAGE_TIMEOUT,
    CITIES,
    SOURCES,
)
from storage import load_existing_keys
from async_worker import run_async_workers



random.shuffle(CITIES)


# =========================================================
# BASIC HELPERS
# =========================================================
def generate_similar_queries(base_query: str) -> list[str]:
    variations = []
    base = (base_query or "").lower().strip()

    replacements = [
        ("restaurant", "cafe"),
        ("restaurant", "diner"),
        ("restaurant", "bistro"),
        ("restaurant", "eatery"),
        ("restaurant", "kebab"),
        ("restaurant", "food"),
    ]

    modifiers = [
        "best",
        "local",
        "small",
        "cheap",
        "top",
    ]

    for old, new in replacements:
        if old in base:
            variations.append(base.replace(old, new))

    for mod in modifiers:
        variations.append(f"{mod} {base}")

    # unique preserve order
    return list(dict.fromkeys([q for q in variations if q and q != base]))


def normalize_place_url(href: str):
    if not href:
        return None

    href = href.strip()

    if "/maps/place/" not in href:
        return None

    return href.split("&")[0]


def should_accept_card(reviews):
    if reviews is None:
        return True

    if reviews > FILTERS["max_reviews"]:
        return False

    if reviews < 3:
        return False

    return True


# =========================================================
# ASYNC PAGE HELPERS
# =========================================================
async def safe_goto_async(
    page,
    url,
    timeout=15000,
    wait_until="domcontentloaded",
    retries=2,
    label="PAGE",
):
    last_error = None

    for attempt in range(retries + 1):
        try:
            await page.goto(url, timeout=timeout, wait_until=wait_until)

            html = await page.content()
            html_lower = html.lower()

            if "access denied" in html_lower:
                raise Exception("blocked page")
            if "unusual traffic" in html_lower:
                raise Exception("blocked page")
            if "blocked" in html_lower:
                raise Exception("blocked page")

            return True

        except Exception as e:
            last_error = e
            print(f"⚠️ {label} GOTO FAIL [{attempt + 1}/{retries + 1}]: {e}")

            try:
                await page.wait_for_timeout(700 * (attempt + 1))
            except Exception:
                pass

    print(f"❌ {label} GOTO FINAL FAIL: {last_error}")
    return False


async def warmup(page):
    print("Warmup...")
    await page.goto("https://www.google.com/?hl=en", timeout=30000)
    await page.wait_for_timeout(3000)


async def open_maps(page):
    print("Maps açılıyor...")
    await page.goto("https://www.google.com/maps?hl=en", timeout=30000)
    await page.wait_for_selector("body", timeout=30000)
    await page.wait_for_timeout(5000)
    print("Maps hazır")


async def search(page, query):
    print("Search URL mode...")

    q = quote(query)
    url = f"https://www.google.com/maps/search/{q}?hl=en"
    print("Search URL:", url)

    ok = await safe_goto_async(
        page,
        url,
        timeout=18000,
        wait_until="domcontentloaded",
        retries=2,
        label="MAPS SEARCH",
    )
    if not ok:
        return False

    for _ in range(6):
        current_url = page.url

        if "/place/" in current_url:
            print("❌ DIRECT PLACE AÇILDI:", current_url)
            return False

        if "google.com/maps" not in current_url:
            print("❌ MAPS HIJACK:", current_url)
            await page.wait_for_timeout(500)
            continue

        feed = page.locator('div[role="feed"]')
        cards = page.locator('a[href*="/maps/place/"]')

        if await feed.count() > 0 or await cards.count() > 0:
            print("🔍 FINAL URL:", current_url)
            return True

        await page.wait_for_timeout(500)

    print("❌ SEARCH RESULT LOAD FAIL")
    return False


async def deep_scroll(page, max_scroll=8):
    feed = page.locator('div[role="feed"]')
    if await feed.count() == 0:
        print("❌ Scroll feed yok")
        return

    last_count = 0
    stagnant_rounds = 0

    for i in range(max_scroll):
        try:
            current_count = await page.locator('a[href*="/maps/place/"]').count()
            print(f"Scroll {i + 1} | Kart sayısı: {current_count}")

            if current_count <= last_count + 1:
                stagnant_rounds += 1
            else:
                stagnant_rounds = 0

            if stagnant_rounds >= 3:
                print("📉 Yeni kart gelmiyor → scroll bitirildi")
                break

            last_count = current_count

            await feed.evaluate("(el) => el.scrollBy(0, 2200)")

            if i < 3:
                await page.wait_for_timeout(350)
            else:
                await page.wait_for_timeout(600)

            if current_count >= 120:
                print("⚠️ Yeterli kart geldi → scroll durduruldu")
                break

        except Exception as e:
            print("SCROLL ERROR:", e)
            break

    print("✅ Scroll tamamlandı")


async def extract_reviews_from_card_async(card: Locator):
    try:
        full_text = (await card.inner_text() or "").strip()

        # örnek: "(123)" "(1.2K)"
        m = re.search(r"\(([\d.,]+[Kk]?)\)", full_text)
        if m:
            raw = m.group(1).strip().lower().replace(",", "")
            if "k" in raw:
                return int(float(raw.replace("k", "")) * 1000)
            return int(float(raw))

        # fallback: aria/text içinde "123 reviews"
        selectors = ["span", "div", "button"]

        for sel in selectors:
            els = card.locator(sel)
            count = min(await els.count(), 30)

            for i in range(count):
                try:
                    el = els.nth(i)

                    aria = await el.get_attribute("aria-label")
                    txt = await el.text_content()

                    for text in [aria, txt]:
                        if not text:
                            continue

                        text = text.strip()

                        m = re.search(r"([\d.,]+[Kk]?)\s+reviews?", text, re.IGNORECASE)
                        if m:
                            raw = m.group(1).strip().lower().replace(",", "")
                            if "k" in raw:
                                return int(float(raw.replace("k", "")) * 1000)
                            return int(float(raw))

                        m = re.search(r"\(([\d.,]+[Kk]?)\)", text)
                        if m:
                            raw = m.group(1).strip().lower().replace(",", "")
                            if "k" in raw:
                                return int(float(raw.replace("k", "")) * 1000)
                            return int(float(raw))

                except Exception:
                    continue

        return None

    except Exception:
        return None


async def collect_place_links_from_feed(maps_page, max_links=None):
    links = []
    seen = set()

    feed = maps_page.locator('div[role="feed"]')
    if await feed.count() == 0:
        print("❌ FEED YOK")
        return links

    cards = feed.locator('div[role="article"]')
    card_count = await cards.count()

    print("🧩 Kart sayısı (article):", card_count)

    for i in range(card_count):
        try:
            card = cards.nth(i)

            link_el = card.locator('a[href*="/maps/place/"]')
            if await link_el.count() == 0:
                continue

            href = normalize_place_url(await link_el.first.get_attribute("href"))
            if not href:
                continue

            reviews = await extract_reviews_from_card_async(card)
            if not should_accept_card(reviews):
                print("⛔ CARD REVIEW FILTER:", reviews)
                continue

            raw_text = (await card.inner_text() or "").strip()
            if not raw_text:
                continue

            first_line = raw_text.split("\n")[0].strip().lower()

            if first_line in {
                "bologna",
                "italy",
                "emilia-romagna",
                "houston",
                "texas",
                "toronto",
                "canada",
                "ontario",
            }:
                print("⛔ GENERIC PLACE SKIP:", first_line)
                continue

            if len(first_line.split()) <= 1:
                print("⛔ SHORT GENERIC SKIP:", first_line)
                continue

            if href in seen:
                continue

            seen.add(href)
            links.append(href)

            if max_links and len(links) >= max_links:
                break

        except Exception as e:
            print("CARD COLLECT ERROR:", e)
            continue

    return links


# =========================================================
# MAIN SCRAPER
# =========================================================
async def run_scraper(page, context, query, max_leads):
    links = []
    existing_keys = load_existing_keys()
    seen_links = set()

    if "maps" in SOURCES:
        print("\n=== MAPS PHASE ===")
        maps_page = await page.context.new_page()

        try:
            await warmup(maps_page)
            await open_maps(maps_page)

            used_queries = set()
            queue = list(query)

            while queue:
                if len(links) >= max_leads * 5:
                    print("🎯 YETERLİ LINK BUFFER OLUŞTU")
                    break

                q = queue.pop(0)

                if not q or q in used_queries:
                    continue

                print(f"🧠 QUERY COUNT: {len(used_queries) + 1}/{MAX_QUERY_EXPANSION}")
                print("🔍 QUERY:", q)

                if len(used_queries) >= MAX_QUERY_EXPANSION:
                    print("🛑 QUERY LIMIT")
                    break

                used_queries.add(q)

                # query expansion
                new_queries = generate_similar_queries(q)
                for nq in new_queries:
                    if nq not in used_queries and nq not in queue:
                        queue.append(nq)

                print("Query:", q)

                success = await search(maps_page, q)
                if not success:
                    continue

                await maps_page.wait_for_selector('div[role="feed"]', timeout=15000)
                await maps_page.wait_for_timeout(2000)
                await deep_scroll(maps_page)

                remaining = max(max_leads - len(links), 1)
                query_links = await collect_place_links_from_feed(
                    maps_page,
                    max_links=max(remaining * 4, 30),
                )

                new_count = 0
                for href in query_links:
                    if href not in seen_links:
                        seen_links.add(href)
                        links.append(href)
                        new_count += 1

                print(f"🔗 Bu query'den gelen yeni link: {new_count} | toplam link: {len(links)}")

                if not query_links:
                    print("⚠️ Bu query'den link çıkmadı → skip")
                    continue

        finally:
            await maps_page.close()
    
    if "yellowpages" in SOURCES:
        print("\n=== YELLOWPAGES PHASE ===")

        yp_page = await page.context.new_page()

        try:
            from yellowpages import scrape_yellowpages
            from filter import apply_filters

            all_yp_results = []

            for q in query:
                print("🔍 YP QUERY:", q)

                yp_results = await scrape_yellowpages(
                    yp_page,
                    query=q,
                    location="",
                    max_results=30
                )

                all_yp_results.extend(yp_results)

            yp_results = all_yp_results

            print("📧 ENRICH BAŞLIYOR...")

            sem = asyncio.Semaphore(5)

            async def enrich_worker(item):
                async with sem:

                    website = item.get("website")

                    if not website:
                        return item

                    if "." not in website:
                        return item

                    bad = ["ccom", "repairr", "plumbinng"]
                    if any(b in website.lower() for b in bad):
                        return item

                    if website.startswith("http://"):
                        website = website.replace("http://", "https://", 1)

                    for attempt in range(2):
                        page2 = await context.new_page()

                        try:
                            await page2.goto(website, timeout=8000, wait_until="domcontentloaded")

                            html = await page2.content()

                            emails = extract_emails(html)

                            if emails:
                                item["email"] = emails[0]
                                print("📧 EMAIL BULUNDU:", item.get("name"))

                            await page2.close()
                            return item

                        except Exception:
                            await page2.close()
                            continue

                    print("❌ SITE FAIL:", website)
                    return item

            tasks = [enrich_worker(item) for item in yp_results]
            yp_results = await asyncio.gather(*tasks)

            print(f"📦 YP sonuç: {len(yp_results)}")

            final_yp = []

            for item in yp_results:
                if not item.get("phone"):
                    continue
                if item.get("website") and not item.get("email"):
                    print("⚠️ WEBSITE VAR AMA EMAIL YOK:", item.get("name"))
                ok, reason = apply_filters(item, FILTERS)

                if not ok:
                    print("⛔ YP FILTER:", item.get("name"), "|", reason)
                    continue

                final_yp.append(item)

            return final_yp

        finally:
            await yp_page.close()


    if not links:
        print("⚠️ Hiç link toplanmadı")
        return []

    print("⚡ ASYNC PROCESSING BAŞLIYOR")

    async_config = {
        "max_results": max_leads,
        "place_page_timeout": PLACE_PAGE_TIMEOUT,
        "enable_google_check": True,
        "google_check_concurrency": 2,
        "website_max_depth": 3,
        "enrich_from_website": ENRICH_FROM_WEBSITE,
        "use_biz_score_filter": USE_BIZ_SCORE_FILTER,
        "biz_score_min": BIZ_SCORE_MIN,
        "use_intent_override": USE_INTENT_OVERRIDE,
        "intent_override_min": INTENT_OVERRIDE_MIN,
        "existing_keys": existing_keys,
        "allow_duplicates": ALLOW_DUPLICATES,
        "existing_keys": existing_keys,
        "headless": False,
        "launch_options": {},
        "context_options": {},
        "filters": FILTERS,
        "email_worker_count": 5,
        "enrich_from_website": True,
    }

    results = await run_async_workers(
        links=links,
        context=context,
        worker_count=5,
        config=async_config,
    )

    if results is None:
        print("❌ run_async_workers None döndürdü")
        return []

    print("✅ Async sonuç:", len(results))
    return results

    