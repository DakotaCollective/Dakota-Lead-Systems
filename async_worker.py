import asyncio
import email
import email
from email.mime import text
from itertools import count
from turtle import mode
from urllib.parse import quote
from helpers import clean_text
from playwright.async_api import async_playwright
from filter import apply_filters
from helpers import (
    clean_text,
    normalize_email,
    normalize_rating,
    normalize_reviews,
    split_address,
    extract_emails,
    extract_instagram_link,
    extract_internal_links,
    is_404_page,
    extract_domain,
    is_bad_website,
    detect_ai_usage,
    has_mx_record,
    detect_buyer_intent_signals,
    classify_page_type,
    build_email_candidate,
    extract_facebook_link,
    merge_email_candidates,
    rank_email_candidates,
    select_best_email,
    score_business_potential,
    score_niche_fit,
    validate_email_pro,
)


BAD_SEARCH_DOMAINS = [
    "google.", "bing.", "yahoo.", "duckduckgo.",
    "facebook.", "instagram.", "linkedin.", "twitter.", "x.com",
    "tiktok.", "pinterest.",
    "yelp.", "tripadvisor.", "foursquare.", "yellowpages.",
    "angi.", "manta.", "mapquest.",
    "ubereats.", "doordash.", "grubhub.", "justeat.", "yemeksepeti.",
    "booking.", "airbnb.",
    "bizapedia.", "opencorporates.",
    "trustpilot.", "sitejabber.",
    "youtube.", "wikipedia.",
]


def is_bad_domain(url: str) -> bool:
    if not url:
        return True
    low = url.lower()
    return any(domain in low for domain in BAD_SEARCH_DOMAINS)


def make_existing_key(item):
    return str(
        item.get("phone")
        or item.get("website")
        or item.get("name")
        or ""
    ).strip().lower()


async def safe_get_text(locator):
    try:
        text = await locator.first.text_content(timeout=800)
        return clean_text(text)
    except Exception:
        return None


async def safe_get_attr(locator, attr):
    try:
        value = await locator.first.get_attribute(attr, timeout=800)
        return clean_text(value)
    except Exception:
        return None


async def collect_outbound_links_async(page, limit=60):
    found = []

    try:
        links = page.locator('a[href]')
        count = min(await links.count(), limit)

        for i in range(count):
            href = await links.nth(i).get_attribute("href")
            if href:
                found.append(href)

    except Exception:
        pass

    return found


async def wait_place_ready(page, rounds=8, delay_ms=250):
    for _ in range(rounds):
        try:
            h1 = await safe_get_text(page.locator("h1"))
            if h1 and len(h1) > 1:
                return True
        except Exception:
            pass

        await page.wait_for_timeout(delay_ms)

    return False


async def safe_goto_async(page, url, timeout=15000, wait_until="domcontentloaded", retries=2, label="PAGE"):
    last_error = None

    for attempt in range(retries + 1):
        try:
            await page.goto(url, timeout=timeout, wait_until=wait_until)
            return True

        except Exception as e:
            last_error = e
            print(f"⚠️ {label} GOTO FAIL [{attempt + 1}/{retries + 1}]: {e}")

            try:
                await page.wait_for_timeout(500 * (attempt + 1))
            except Exception:
                pass

    print(f"❌ {label} GOTO FINAL FAIL: {last_error}")
    return False


async def fetch_page_bundle_async(page, url):
        ok = await safe_goto_async(
            page,
            url,
            timeout=18000,
            wait_until="domcontentloaded",
            retries=1,
            label="SITE"
        )

        if not ok:
            return None

        try:
            await page.wait_for_timeout(250)
            html = await page.content()

            if is_404_page(html):
                return None

            links = await collect_outbound_links_async(page, limit=120)
            facebook = extract_facebook_link(links)
            return {
                "html": html,
                "facebook": facebook,
                "links": links,
                
            }

        except Exception:
            return None


async def extract_data_async(page):
    loaded = await wait_place_ready(page)

    if not loaded:
        print("⚠️ EXTRACT LOAD FAIL")
        return None

    try:
        name = await safe_get_text(page.locator("h1"))
        if not name or len(name) < 2:
            print("⛔ NAME YOK → SKIP")
            return None

        phone = await safe_get_text(page.locator('[data-item-id^="phone"]'))

        website = (
            await safe_get_attr(page.locator('a[data-item-id="authority"]'), "href")
            or await safe_get_attr(page.locator('a[aria-label*="Website"]'), "href")
            or await safe_get_attr(page.locator('a[aria-label*="Web site"]'), "href")
        )

        address_raw = (
            await safe_get_text(page.locator('[data-item-id="address"]'))
            or await safe_get_text(page.locator('button[data-item-id="address"]'))
        )

        rating_text = (
            await safe_get_attr(page.locator('span[role="img"]'), "aria-label")
            or await safe_get_text(page.locator('span[role="img"]'))
        )

        reviews_text = (
            await safe_get_text(page.locator('button[jsaction*="pane.reviewChart.moreReviews"]'))
            or await safe_get_text(page.locator('div[role="main"] button'))
        )

        address, city, country = split_address(address_raw)
        rating = normalize_rating(rating_text) or 0
        reviews = normalize_reviews(reviews_text) or 0

        links = await collect_outbound_links_async(page)
        instagram = extract_instagram_link(links)
        facebook = extract_facebook_link(links)

        return {
            "name": name,
            "phone": phone,
            "email": None,
            "emails": [],
            "website": website,
            "address": address,
            "city": city,
            "country": country,
            "rating": rating,
            "reviews": reviews,
            "instagram": instagram,
            "source": "maps",
            "url": page.url,
            "email_status": "none",
            "email_score": 0,
            "email_reason": "no_email",
            "biz_score": 0,
            "biz_reason": "",
            "intent_score": 0,
            "intent_reason": "",
            "intent_flags": [],
            "is_hiring": False,
            "has_recent_activity": False,
            "is_expanding": False,
            "has_ai": False,
            "lead_temperature": "cold",
        }

    except Exception as e:
        print("❌ EXTRACT ASYNC ERROR:", e)
        return None
        

async def has_real_website_via_google_async(page, name, city, cache, sem):
    if not name:
        return False

    cache_key = f"{(name or '').strip().lower()}__{(city or '').strip().lower()}"
    if cache_key in cache:
        return cache[cache_key]

    from helpers import is_strong_business_website
    from urllib.parse import quote
    import urllib.parse

    queries = [
        f'"{name}" "{city}" official website',
        f'"{name}" "{city}" contact',
        f'"{name}" "{city}" homepage',
    ]

    async with sem:
        for q in queries:
            url = f"https://www.google.com/search?q={quote(q)}&hl=en"

            ok = await safe_goto_async(
                page,
                url,
                timeout=12000,
                wait_until="domcontentloaded",
                retries=1,
                label="GOOGLE CHECK"
            )

            if not ok:
                continue

            await page.wait_for_timeout(800)

            links = page.locator('a[href]')
            count = min(await links.count(), 10)

            for i in range(count):
                href = await links.nth(i).get_attribute("href")

                if not href:
                    continue

                if href.startswith("/"):
                    continue

                if "url?q=" in href:
                    href = href.split("url?q=")[1].split("&")[0]
                    href = urllib.parse.unquote(href)

                if not is_strong_business_website(href):
                    continue

                print("🌐 GOOGLE ADAY SITE:", href)

                ok_site = await safe_goto_async(
                    page,
                    href,
                    timeout=8000,
                    wait_until="domcontentloaded",
                    retries=1,
                    label="SITE VERIFY"
                )

                if not ok_site:
                    continue

                try:
                    html = await page.content()
                    text = html.lower()

                    clean_name = (name or "").lower().replace(" ", "")

                    # 🔥 NAME MATCH CHECK
                    name_words = (name or "").lower().split()

                    match_count = 0

                    for word in name_words:
                        if len(word) > 3 and word in text:
                            match_count += 1

                    if match_count >= 2:
                        print("✅ GERÇEK WEBSITE DOĞRULANDI:", href)
                        cache[cache_key] = True
                        return True
                    else:
                        print("❌ SAHTE / ZAYIF MATCH:", href)

                except Exception:
                    continue

    cache[cache_key] = False
    return False

       





async def enrich_from_website_async(page, website_url, max_depth=3):
    result = {
        "email": None,
        "emails": [],
        "instagram": None,
        "intent_score": 0,
        "intent_reason": "",
        "intent_flags": [],
        "is_hiring": False,
        "has_recent_activity": False,
        "is_expanding": False,
        "has_ai": False,
        "email_status": "none",
        "email_score": 0,
        "email_reason": "no_email",
    }

    if not website_url or is_bad_website(website_url):
        return result

    checked_urls = set()
    queue = [website_url, website_url.rstrip("/") + "/contact"]
    email_map = {}
    email_order = 0

    while queue and len(checked_urls) < max_depth:
        url = queue.pop(0)

        if not url or url in checked_urls:
            continue

        checked_urls.add(url)
        print("🌐 WEBSITE CHECK:", url)

        bundle = await fetch_page_bundle_async(page, url)
        if not bundle:
            continue

        html = bundle["html"]
        links = bundle["links"]

        if detect_ai_usage(html):
            result["has_ai"] = True

        intent_data = detect_buyer_intent_signals(
            html,
            current_url=url,
            links=links,
        )

        if intent_data["intent_score"] > result["intent_score"]:
            result["intent_score"] = intent_data["intent_score"]
            result["intent_reason"] = intent_data["intent_reason"]
            result["intent_flags"] = intent_data["intent_flags"]

        if intent_data.get("is_hiring"):
            result["is_hiring"] = True
        if intent_data.get("has_recent_activity"):
            result["has_recent_activity"] = True
        if intent_data.get("is_expanding"):
            result["is_expanding"] = True

        emails = extract_emails(html)
        mailto_emails = []

        for link in links:
            if link and link.startswith("mailto:"):
                email = normalize_email(link.replace("mailto:", "").split("?")[0])
                if email:
                    mailto_emails.append(email)

        emails = list(dict.fromkeys(emails + mailto_emails))
        page_type = classify_page_type(url)
        default_source_type = "contact_page" if page_type == "contact" else "homepage_html"

        for email in emails:
            if email in mailto_emails:
                source_type = "mailto"
            elif "%40" in email or "%2e" in email:
                source_type = "js_rendered"
            else:
                source_type = default_source_type

            candidate = build_email_candidate(
                email,
                website_url,
                url,
                source_type=source_type,
                page_type=page_type,
                order=email_order,
            )

            email_order += 1

            if email in email_map:
                email_map[email] = merge_email_candidates(email_map[email], candidate)
            else:
                email_map[email] = candidate

        if len(email_map) < 4:
            internal_links = extract_internal_links(html, url, limit=4)

            for internal_link in internal_links:
                if internal_link not in checked_urls and internal_link not in queue:
                    queue.append(internal_link)

        if not result["instagram"]:
            insta = extract_instagram_link(links)
            if insta:
                result["instagram"] = insta
    email_candidates = list(email_map.values())
    ranked = rank_email_candidates(
        email_candidates,
        validate_func=validate_email_pro
)
    best_email, best_data = select_best_email(ranked)

    if best_email and best_data:
        result["email"] = best_email
        result["email_status"] = best_data.get("status", "unknown")
        result["email_score"] = best_data.get("score", 0)
        result["email_reason"] = best_data.get("reason", "")
    else:
        result["email_status"] = "none"
        result["email_score"] = 0
        result["email_reason"] = "no_email"

    result["emails"] = ranked
    return result


def resolve_filter_result(filter_result):
    if isinstance(filter_result, tuple):
        ok = bool(filter_result[0])
        reason = filter_result[1] if len(filter_result) > 1 else "filter_fail"
        return ok, reason

    return bool(filter_result), "filter_fail"


def compute_lead_temperature(biz_score, intent_score):
    if intent_score >= 70 or biz_score >= 60:
        return "hot"
    if intent_score >= 35 or biz_score >= 30:
        return "warm"
    return "cold"


async def deep_email_hunt_google(page, name, city):
    from urllib.parse import quote

    queries = [
        f'"{name}" "{city}" email',
        f'"{name}" "{city}" contact',
        f'"{name}" "{city}" gmail',
    ]

    for q in queries:
        url = f"https://www.google.com/search?q={quote(q)}&hl=en"

        ok = await safe_goto_async(page, url, label="DEEP EMAIL")
        if not ok:
            continue

        await page.wait_for_timeout(800)

        html = await page.content()

        emails = extract_emails(html)
        if emails:
            return emails[0]

        links = page.locator('a[href]')
        count = min(await links.count(), 5)

        for i in range(count):
            href = await links.nth(i).get_attribute("href")

            if not href:
                continue

            if "url?q=" in href:
                href = href.split("url?q=")[1].split("&")[0]

            if is_bad_domain(href):
                continue

            ok = await safe_goto_async(page, href, timeout=6000)
            if not ok:
                continue

            html = await page.content()
            emails = extract_emails(html)

            if emails:
                return emails[0]

    return None




async def process_business(page, google_page, website_page, link, config, google_cache, google_sem):
    
    if not link or link == "#" or not link.startswith("http"):
        print("⛔ INVALID LINK SKIP:", link)
        return None

    ok = await safe_goto_async(page, link, timeout=15000)
    if not ok:
        return None

    item = await extract_data_async(page)
    if not item:
        return None
    print("🔍 WEBSITE RAW:", item.get("website"))
    # =========================
    # WEBSITE HARD FILTER
    # =========================

    from helpers import is_real_business_website

    website = item.get("website")

    from helpers import is_strong_business_website

    website = item.get("website")

    

   

   
    

    has_real_site = await has_real_website_via_google_async(
        google_page,
        item.get("name"),
        item.get("city"),
        google_cache,
        google_sem
    )

    if has_real_site:
        print("⛔ GOOGLE'DA WEBSITE VAR → SKIP")
        return None
        

    # =========================
    # 1. SOFT FILTER
    # =========================
    soft_config = dict(config)
    soft_config["require_email"] = config["filters"]["require_email"]

    filter_ok, filter_reason = resolve_filter_result(apply_filters(item, soft_config))

    if not filter_ok:
        print(f"⛔ HARD FILTER: {item.get('name')} | {filter_reason}")
        return None

   

    # =========================
    # 3. EMAIL HUNT
    # =========================
    if not item.get("email"):

        email = await deep_email_hunt_google(
            google_page,
            item.get("name"),
            item.get("city")
        )
        if not email and item.get("instagram"):
            email = await extract_email_from_instagram(
                website_page,
                item["instagram"]
            )

        if not email and item.get("facebook"):
            email = await extract_email_from_facebook(
                website_page,
                item["facebook"]
            )

        if not email:
            html = await page.content()
            emails = extract_emails(html)
            if emails:
                email = emails[0]

        if email:
            item["email"] = email

    # =========================
    # 4. VALIDATION
    # =========================
    if item.get("email"):
        email = item["email"]
        domain = extract_domain(email)

        if domain in ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]:
            print("⚠️ FREE MAIL AMA KABUL:", email)

        domain = extract_domain(item["email"])

        if not has_mx_record(domain):
            print("⚠️ MX YOK AMA DEVAM")

        if item.get("website"):
            site_domain = extract_domain(item["website"])
            
            if site_domain != domain:
                print("⚠️ DOMAIN MISMATCH (IGNORE)")
        

    # =========================
    # 5. FINAL EMAIL CHECK
    # =========================
    if config.get("require_email", False):
        if not item.get("email"):
            print("⛔ FINAL NO EMAIL")
            return None
    # =========================
    # 6. FINAL FILTER
    # =========================
    filter_ok, filter_reason = resolve_filter_result(apply_filters(item, config))

    if not filter_ok:
        print(f"⛔ FINAL FILTER: {item.get('name')} | {filter_reason}")
        return None

    print(f"✔ EKLENDİ: {item.get('name')}")
    return item

async def worker(name, queue, results, context, config, google_cache, google_sem, result_lock):
    page = await context.new_page()
    google_page = await context.new_page() if config.get("enable_google_check", True) else None
    website_page = await context.new_page() if config.get("enrich_from_website", True) else None

    try:
        while True:
            link = await queue.get()

            if link is None:
                queue.task_done()
                break

            try:
                item = await process_business(
                    page=page,
                    google_page=google_page,
                    website_page=website_page,
                    link=link,
                    config=config,
                    google_cache=google_cache,
                    google_sem=google_sem,
                )

                if item:
                    async with result_lock:
                        results.append(item)

                        max_results = config.get("max_results")
                        if max_results and len(results) >= max_results:
                            print("🎯 TARGET TAMAMLANDI")
                            
                            # queue temizle
                            while not queue.empty():
                                try:
                                    queue.get_nowait()
                                    queue.task_done()
                                except:
                                    break

                            break

            except Exception as e:
                print(f"❌ Worker {name} error: {e}")

            finally:
                queue.task_done()

    finally:
        await page.close()
        if google_page:
            await google_page.close()
        if website_page:
            await website_page.close()


async def run_async_workers(links, context, worker_count=5, config=None):
    config = config or {}

    queue = asyncio.Queue()
    results = []
    result_lock = asyncio.Lock()

    google_cache = config.get("google_cache") or {}
    config["google_cache"] = google_cache

    # unique link
    seen = set()
    unique_links = []
    for link in links:
        if link and link not in seen:
            seen.add(link)
            unique_links.append(link)

    max_results = config.get("max_results")
    if max_results:
        unique_links = unique_links[: max_results * 5]

    for link in unique_links:
        await queue.put(link)

    google_sem = asyncio.Semaphore(config.get("google_check_concurrency", 3))

    # 🔥 WORKERLARI BAŞLAT
    workers = []
    for i in range(worker_count):
        task = asyncio.create_task(
            worker(
                name=f"W{i}",
                queue=queue,
                results=results,
                context=context,
                config=config,
                google_cache=google_cache,
                google_sem=google_sem,
                result_lock=result_lock
            )
        )
        workers.append(task)

    # 🔥 STOP SIGNAL
    for _ in range(worker_count):
        await queue.put(None)

    # 🔥 QUEUE BİTENE KADAR BEKLE
    await queue.join()

    # 🔥 WORKERLARI BEKLE
    await asyncio.gather(*workers, return_exceptions=True)

    return results
        

        
  



async def find_email_via_google(page, name, city):
    from urllib.parse import quote

    query = f'"{name}" "{city}" email contact'
    url = f"https://www.google.com/search?q={quote(query)}&hl=en"

    ok = await safe_goto_async(page, url, label="GOOGLE EMAIL")
    if not ok:
        return None

    await page.wait_for_timeout(600)

    html = await page.content()
    emails = extract_emails(html)

    return emails[0] if emails else None


async def extract_email_from_instagram(page, url):
    ok = await safe_goto_async(page, url, label="INSTAGRAM")
    if not ok:
        return None

    await page.wait_for_timeout(1500)

    html = await page.content()
    emails = extract_emails(html)

    return emails[0] if emails else None



async def extract_email_from_facebook(page, url):
    ok = await safe_goto_async(page, url, label="FACEBOOK")
    if not ok:
        return None

    await page.wait_for_timeout(1500)

    html = await page.content()
    emails = extract_emails(html)

    

    return emails[0] if emails else None
 
   