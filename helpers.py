# helpers.py
import re
import smtplib
from urllib.parse import urljoin, urlparse
MX_CACHE: dict[str, bool] = {}
SMTP_CACHE: dict[str, bool | None] = {}
CATCH_ALL_CACHE: dict[str, bool] = {}



EMAIL_REGEX = r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"

BAD_EMAIL_PREFIXES = {
    "example@",
    "test@",
    "your@",
    "name@",
    "email@",
    "username@",
}

BAD_EMAIL_EXACT = {
    "example@example.com",
    "test@test.com",
    "you@example.com",
}

CONTACT_KEYWORDS = [
    "contact",
    "contact-us",
    "contactus",
    "about",
    "about-us",
    "team",
    "staff",
    "support",
    "help",
    "legal",
    "impressum",
    "iletisim",
    "hakkimizda",
    "kurumsal",
    "biz-kimiz",
]

import dns.resolver


import random
import string


def extract_domain(url_or_email):
    if not url_or_email:
        return ""

    try:
        # email ise
        if "@" in url_or_email:
            return url_or_email.split("@")[-1].lower()

        # url ise
        from urllib.parse import urlparse
        parsed = urlparse(url_or_email)
        domain = parsed.netloc.lower()

        if domain.startswith("www."):
            domain = domain.replace("www.", "")

        return domain

    except:
        return ""



def is_catch_all(domain):
    if domain in CATCH_ALL_CACHE:
        return CATCH_ALL_CACHE[domain]

    try:
        fake = ''.join(random.choices(string.ascii_lowercase, k=12)) + f"@{domain}"

        result = smtp_check(fake)

        # eğer fake email bile valid → catch-all
        is_catch = result is True

    except:
        is_catch = False

    CATCH_ALL_CACHE[domain] = is_catch
    return is_catch





def smtp_check(email):
    if email in SMTP_CACHE:
        return SMTP_CACHE[email]

    try:
        domain = email.split("@")[-1]

        records = dns.resolver.resolve(domain, "MX")
        mx_record = str(records[0].exchange)

        server = smtplib.SMTP(timeout=5)
        server.connect(mx_record)
        server.helo("test.com")
        server.mail("test@test.com")
        code, _ = server.rcpt(email)
        server.quit()

        result = (code == 250)

    except:
        result = None  # unknown

    SMTP_CACHE[email] = result
    return result



def has_mx_record(domain):
    if domain in MX_CACHE:
        return MX_CACHE[domain]

    try:
        records = dns.resolver.resolve(domain, "MX")
        result = len(records) > 0
    except:
        result = False

    MX_CACHE[domain] = result
    return result


def clean_text(value):
    if value is None:
        return None

    value = str(value).strip()
    return value if value else None




def normalize_email(email):
    if not email:
        return None

    email = str(email).strip().lower()
    email = email.replace("mailto:", "").strip()
    email = email.split("?")[0]
    email = email.strip(" '\"<>);,]}")
    return email or None


def is_valid_email_candidate(email):
    email = normalize_email(email)
    if not email:
        return False

    if not re.fullmatch(EMAIL_REGEX, email, re.IGNORECASE):
        return False

    if email in BAD_EMAIL_EXACT:
        return False

    if any(email.startswith(prefix) for prefix in BAD_EMAIL_PREFIXES):
        return False

    return True


def deobfuscate_emails(text):
    if not text:
        return text

    replacements = [
        (r"\s*\[\s*at\s*\]\s*", "@"),
        (r"\s*\(\s*at\s*\)\s*", "@"),
        (r"\s+at\s+", "@"),
        (r"\s*\[\s*dot\s*\]\s*", "."),
        (r"\s*\(\s*dot\s*\)\s*", "."),
        (r"\s+dot\s+", "."),
    ]

    fixed = str(text)

    for pattern, repl in replacements:
        fixed = re.sub(pattern, repl, fixed, flags=re.IGNORECASE)

    return fixed


def score_email(email: str):
    email = email.lower().strip()

    score = 0
    reason = []

    # 🔥 kötü patternler
    bad_patterns = [
        "info@", "contact@", "hello@", "admin@", "support@", "sales@"
    ]

    if any(email.startswith(p) for p in bad_patterns):
        score -= 2
        reason.append("generic")

    # 🔥 domain kontrol
    bad_domains = [
        "gmail.com", "yahoo.com", "hotmail.com", "outlook.com"
    ]

    domain = email.split("@")[-1]

    if domain in bad_domains:
        score -= 2
        reason.append("free_domain")
    else:
        score += 2
        reason.append("custom_domain")

    # 🔥 isim içeriyor mu
    name_parts = email.split("@")[0]

    if "." in name_parts or len(name_parts) > 6:
        score += 1
        reason.append("looks_real")

    # 🔥 çok kısa mı
    if len(name_parts) <= 3:
        score -= 2
        reason.append("too_short")

    # 🔥 sonuç
    if score >= 2:
        level = "high"
    elif score >= 0:
        level = "medium"
    else:
        level = "low"

    return level, score, ",".join(reason)




def extract_emails(text):
    if not text:
        return []

    text = deobfuscate_emails(text)
    found = set()

    # normal email regex
    for match in re.findall(EMAIL_REGEX, text, re.IGNORECASE):
        email = normalize_email(match)
        if is_valid_email_candidate(email):
            found.add(email)

    # mailto:
    for match in re.findall(r"mailto:([^\s\"\'<>]+)", text, re.IGNORECASE):
        email = normalize_email(match)
        if is_valid_email_candidate(email):
            found.add(email)

    return sorted(found)


def extract_first_email(text):
    """
    Backward compatibility için bırakıldı.
    Eski scraper extract_first_email import ediyorsa patlamasın.
    """
    emails = extract_emails(text)
    return emails[0] if emails else None


def extract_first_phone_from_text(text):
    if not text:
        return None

    match = re.search(r'(\+?\d[\d\s\-\(\)]{6,}\d)', text)
    return match.group(1).strip() if match else None

def is_404_page(html):
    if not html:
        return True

    text = html.lower()

    keywords = [
        "404",
        "not found",
        "page not found",
        "file not found",
        "doesn't exist",
        "error 404"
    ]

    return any(k in text for k in keywords)



def extract_instagram_link(links):
    for href in links:
        if href and "instagram.com" in href.lower():
            return href
    return None



  


def extract_facebook_link(links):
    for href in links:
        if href and "facebook.com" in href.lower():
            return href
    return None


def extract_linkedin_link(links):
    for href in links:
        if href and "linkedin.com" in href.lower():
            return href
    return None


def normalize_reviews(value):
    if value is None:
        return None

    value = str(value).lower().replace(",", "")

    # 120 reviews
    match = re.search(r"(\d+)\s*(review|yorum|değerlendirme)", value)
    if match:
        return int(match.group(1))

    # 4.3 (120)
    match = re.search(r"\((\d+)\)", value)
    if match:
        return int(match.group(1))

    # fallback
    match = re.search(r"\d+", value)
    if match:
        return int(match.group())

    return None

   


def normalize_rating(value):
    if value is None:
        return None

    value = str(value).strip().replace(",", ".")
    match = re.search(r"\d+(\.\d+)?", value)
    return float(match.group()) if match else None


def get_domain(url):
    try:
        return urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        return None


def same_domain(url1, url2):
    try:
        d1 = get_domain(url1)
        d2 = get_domain(url2)
        return bool(d1 and d2 and d1 == d2)
    except Exception:
        return False


def is_bad_website(url):
    if not url:
        return True

    bad_domains = [
        "google.com",
        "g.page",
        "facebook.com",
        "instagram.com",
        "youtube.com",
        "tiktok.com",
        "linkedin.com",
        "x.com",
        "twitter.com",
        "maps.google.com",
    ]

    domain = get_domain(url)
    if not domain:
        return True

    return any(bad in domain for bad in bad_domains)


def extract_internal_links(html, base_url, limit=10):
    """
    Aynı domaine ait contact/about/team/support vs. tarzı
    sayfaları önceliklendirir.
    """
    if not html or not base_url:
        return []

    raw_links = re.findall(r'href=["\'](.*?)["\']', html, re.IGNORECASE)
    normalized = []

    for href in raw_links:
        if not href:
            continue

        href = href.strip()

        if href.startswith("#"):
            continue
        if href.startswith("javascript:"):
            continue
        if href.startswith("tel:"):
            continue
        if href.startswith("mailto:"):
            continue

        full = urljoin(base_url, href)

        if same_domain(full, base_url):
            normalized.append(full)

    # unique preserve order
    unique_links = list(dict.fromkeys(normalized))

    scored = []

    for link in unique_links:
        low = link.lower()
        score = 0

        for kw in CONTACT_KEYWORDS:
            if kw in low:
                score += 10

        # contact sayfaları daha önemli
        if "contact" in low or "iletisim" in low:
            score += 10

        if score > 0:
            scored.append((score, link))

    scored.sort(key=lambda x: x[0], reverse=True)

    return [link for score, link in scored[:limit]]



   
def split_address(address_text):
    """
    Çok zeki değil ama pratik:
    son virgülden city tahmin etmeye çalışır.
    country boş bırakılır, config ile filtrelenebilir ya da sonra enrichment yapılır.
    """
    if not address_text:
        return None, None, None

    address_text = address_text.strip()
    city = None
    country = None

    if "," in address_text:
        parts = [p.strip() for p in address_text.split(",") if p.strip()]
        if parts:
            city = parts[-1]

    return address_text, city, country




    

from urllib.parse import unquote

FREE_EMAIL_DOMAINS = {
    "gmail.com", "hotmail.com", "outlook.com", "yahoo.com",
    "icloud.com", "aol.com", "mail.com", "gmx.com", "proton.me", "protonmail.com"
}

ROLE_PREFIXES = {
    "info", "contact", "sales", "hello", "office", "admin", "support", "team"
}

BAD_LOCAL_PARTS = {
    "test", "example", "demo", "sample", "noreply", "no-reply", "donotreply", "do-not-reply"
}


def decode_email(email):
    if not email:
        return None

    fixed = email.strip()

    # bazen iki kere encode oluyor: info%252dsb3@... gibi
    for _ in range(3):
        new_fixed = unquote(fixed)
        if new_fixed == fixed:
            break
        fixed = new_fixed

    return fixed.strip()


def normalize_email_strict(email):
    email = decode_email(email)
    email = normalize_email(email)
    return email


def email_basic_checks(email):
    email = normalize_email_strict(email)

    if not email:
        return {"ok": False, "reason": "empty"}

    if not is_valid_email_candidate(email):
        return {"ok": False, "reason": "regex_fail"}

    local, _, domain = email.partition("@")

    if not local or not domain:
        return {"ok": False, "reason": "split_fail"}

    if ".." in email:
        return {"ok": False, "reason": "double_dot"}

    if local.startswith(".") or local.endswith("."):
        return {"ok": False, "reason": "bad_local"}

    if domain.startswith("-") or domain.endswith("-"):
        return {"ok": False, "reason": "bad_domain"}

    return {"ok": True, "reason": "ok"}


def get_email_source_score(source):
    scores = {
        "contact_page": 50,
        "homepage_html": 45,
        "mailto": 55,
        "js_rendered": 40,
        "unknown": 15,
    }
    return scores.get(source or "unknown", 15)


def get_domain_quality_score(email, website_url=None):
    email = normalize_email_strict(email)
    if not email:
        return 0

    _, _, email_domain = email.partition("@")
    score = 0

    if has_mx_record(email_domain):
        score += 25

    if website_url:
        site_domain = get_domain(website_url)
        if site_domain:
            site_domain = site_domain.replace("www.", "")
            email_domain = email_domain.replace("www.", "")

            if email_domain == site_domain:
                score += 20
            elif email_domain.endswith(site_domain) or site_domain.endswith(email_domain):
                score += 10

    if email_domain in FREE_EMAIL_DOMAINS:
        score -= 5

    return score


def get_local_part_score(email):
    email = normalize_email_strict(email)
    if not email:
        return 0

    local = email.split("@")[0].lower()
    score = 0

    if local in ROLE_PREFIXES:
        score += 18

    if local in BAD_LOCAL_PARTS:
        score -= 40

    if len(local) < 2:
        score -= 20

    if "%" in local:
        score -= 20

    if re.search(r"[^\w.\-+]", local):
        score -= 10

    return score


def validate_email_pro(email, website_url=None, source="unknown"):
    email = normalize_email_strict(email)

    basic = email_basic_checks(email)
    if not basic["ok"]:
        return {
            "email": email,
            "status": "reject",
            "score": 0,
            "reason": basic["reason"]
        }

    local, _, domain = email.partition("@")

    score = 0
    reasons = []

    # 🔥 SOURCE
    source_score = get_email_source_score(source)
    score += source_score
    reasons.append(f"source:{source}")

    # 🔥 MX
    if has_mx_record(domain):
        score += 25
        reasons.append("mx_ok")
    else:
        return {
            "email": email,
            "status": "reject",
            "score": 0,
            "reason": "no_mx"
        }

    # 🔥 DOMAIN MATCH
    if website_url:
        site_domain = get_domain(website_url)
        if site_domain:
            site_domain = site_domain.replace("www.", "")
            domain_clean = domain.replace("www.", "")

            if domain_clean == site_domain:
                score += 25
                reasons.append("domain_match")
            elif domain_clean.endswith(site_domain):
                score += 10
                reasons.append("partial_match")

    # 🔥 LOCAL PART
    local_score = get_local_part_score(email)
    score += local_score

    # 🔥 SMTP (sadece yeterince güçlü candidate için)
    if score >= 40:
        smtp_result = smtp_check(email)

        if smtp_result is True:
            score += 20
            reasons.append("smtp_valid")

        elif smtp_result is False:
            score -= 25
            reasons.append("smtp_fail")

    # 🔥 CATCH ALL
    if score >= 40 and is_catch_all(domain):
        score -= 10
        reasons.append("catch_all")

    # 🔥 clamp
    score = max(0, min(score, 100))

    # 🔥 STATUS
    if score >= 75:
        status = "high"
    elif score >= 50:
        status = "medium"
    elif score >= 30:
        status = "low"
    else:
        status = "reject"

    return {
        "email": email,
        "status": status,
        "score": score,
        "reason": ",".join(reasons)
    }
def extract_outbound_links(page):
    found = []

    try:
        links = page.locator('a[href^="http"]')
        count = min(links.count(), 60)

        for i in range(count):
            href = links.nth(i).get_attribute("href")
            if href:
                found.append(href)

    except Exception:
        pass

    return found


# ================================
# MULTI EMAIL ENGINE
# ================================

def classify_page_type(url: str):
    if not url:
        return "unknown"

    u = url.lower()

    if "contact" in u:
        return "contact"
    if "about" in u:
        return "about"
    if "team" in u:
        return "team"
    if "privacy" in u:
        return "privacy"
    return "homepage"


def build_email_candidate(email, website_url, source_url, source_type, page_type, order=0):
    domain = extract_domain(email)
    website_domain = extract_domain(website_url)

    return {
        "email": email,
        "domain": domain,
        "website_domain": website_domain,
        "domain_match": domain == website_domain,
        "source_url": source_url,
        "source_type": source_type,
        "page_type": page_type,
        "found_count": 1,
        "first_seen_order": order,

        # validation placeholders
        "mx_valid": None,
        "smtp_valid": None,
        "score": 0,
        "status": "unknown",
        "reason": ""
    }



def merge_email_candidates(existing, new):
    if existing["email"] != new["email"]:
        return existing

    existing["found_count"] += 1

    priority = {
        "contact": 0,
        "about": 1,
        "team": 2,
        "homepage": 3,
        "privacy": 4,
        "unknown": 5,
    }

    old_rank = priority.get(existing.get("page_type"), 99)
    new_rank = priority.get(new.get("page_type"), 99)

    if new_rank < old_rank:
        existing["page_type"] = new["page_type"]
        existing["source_url"] = new["source_url"]

    return existing


def score_email_candidate(c, validate_func=None):
    score = 0
    reasons = []

    email = c["email"]
    local = email.split("@")[0]
    domain = c["domain"]
    website_domain = c["website_domain"]

    # =========================
    # SOURCE POWER
    # =========================
    if c["page_type"] == "contact":
        score += 50
        reasons.append("contact_page")

    elif c["page_type"] == "homepage":
        score += 20
        reasons.append("homepage")

    elif c["page_type"] == "about":
        score += 10

    # SOURCE TYPE BOOST
    if c["source_type"] == "contact_page":
        score += 20

    elif c["source_type"] == "homepage_html":
        score += 5

    elif c["source_type"] == "mailto":
        score += 25

    elif c["source_type"] == "js_rendered":
        score += 15

    # =========================
    # DOMAIN MATCH
    # =========================
    if domain == website_domain:
        score += 30
        reasons.append("domain_match")
    else:
        score -= 15

    # =========================
    # FREE EMAIL PENALTY
    # =========================
    free_domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]

    if domain in free_domains:
        score -= 30
        reasons.append("free_email")

    # =========================
    # LOCAL PART QUALITY
    # =========================
    bad_locals = ["noreply", "no-reply", "donotreply", "test", "example"]

    if any(b in local for b in bad_locals):
        score -= 50
        reasons.append("bad_local")

    good_locals = ["sales", "contact", "info", "hello", "team"]

    if any(g in local for g in good_locals):
        score += 10

    if len(local) <= 2:
        score -= 10

    # =========================
    # MULTI PAGE BONUS
    # =========================
    if c["found_count"] > 1:
        score += 20
        reasons.append("multi_page")

    # =========================
    # VALIDATION SYSTEM
    # =========================
    if validate_func:
        val = validate_func(
            email,
            c["source_url"],
            source=c["source_type"]
        )

        if val["status"] == "reject":
            c["score"] = 0
            c["status"] = "invalid"
            c["reason"] = "invalid"
            return c

        score += val.get("score", 0)
        c["status"] = val.get("status", "unknown")
        reasons.append(val.get("reason", ""))

    # =========================
    # FINAL
    # =========================
    c["score"] = score
    c["reason"] = ",".join(reasons)

    return c


def rank_email_candidates(candidates, validate_func=None):
    scored = []

    for c in candidates:
        scored.append(score_email_candidate(c, validate_func))

    scored.sort(key=lambda x: (
        x["score"],
        x["domain_match"],
        x["found_count"],
        -x["first_seen_order"]
    ), reverse=True)

    return scored


def select_best_email(candidates):
    if not candidates:
        return None, None

    best = candidates[0]
    return best["email"], best


def score_business_potential(item):
    score = 0
    reasons = []

    reviews = item.get("reviews") or 0
    rating = item.get("rating") or 0
    website = item.get("website")
    instagram = item.get("instagram")

    # 🔥 REVIEW
    if reviews < 50:
        score += 30
        reasons.append("low_reviews")

    elif reviews < 150:
        score += 15

    else:
        score -= 20
        reasons.append("too_big")

    # 🔥 RATING
    if rating and rating < 4.2:
        score += 15
        reasons.append("needs_improvement")

    # 🔥 WEBSITE
    if not website:
        score += 25
        reasons.append("no_website")

    # 🔥 INSTAGRAM
    if instagram:
        score += 10
        reasons.append("has_instagram")

    return {
        "score": score,
        "reason": ",".join(reasons)
    }

def detect_ai_usage(html):
    if not html:
        return False

    html = html.lower()

    ai_keywords = [
    "openai",
    "gpt",
    "ai assistant",
    "intercom",
    "drift",
    "tawk.to",
    "crisp.chat",
    "zendesk chat"
]

    return any(k in html for k in ai_keywords)



def text_contains_any(text, keywords):
    if not text:
        return False

    text = text.lower()
    return any(k.lower() in text for k in keywords)


def count_keyword_hits(text, keywords, max_hits=999):
    if not text:
        return 0

    text = text.lower()
    hits = 0

    for kw in keywords:
        if kw.lower() in text:
            hits += 1
            if hits >= max_hits:
                break

    return hits


def detect_buyer_intent_signals(html, current_url="", links=None):
    if not html:
        return {
            "intent_score": 0,
            "intent_reason": "",
            "intent_flags": [],
            "is_hiring": False,
            "has_recent_activity": False,
            "is_expanding": False,
        }

    if links is None:
        links = []

    html_l = html.lower()
    url_l = (current_url or "").lower()
    all_link_text = " ".join([str(x).lower() for x in links if x])

    score = 0
    reasons = []
    flags = []

    # =========================
    # HIRING SIGNALS
    # =========================
    hiring_keywords = [
        "we are hiring",
        "we're hiring",
        "join our team",
        "join the team",
        "career",
        "careers",
        "jobs",
        "job opening",
        "open position",
        "open positions",
        "vacancy",
        "vacancies",
        "work with us",
        "employment opportunities",
        "apply now"
    ]

    hiring_link_domains = [
        "indeed.com",
        "glassdoor.com",
        "lever.co",
        "greenhouse.io",
        "workable.com",
        "ziprecruiter.com"
    ]

    hiring_hits = count_keyword_hits(html_l, hiring_keywords, max_hits=3)

    if hiring_hits >= 1:
        score += 30 + ((hiring_hits - 1) * 10)
        reasons.append("hiring_signal")
        flags.append("hiring")
    if any(d in all_link_text for d in hiring_link_domains):
        score += 25
        reasons.append("job_platform_link")
        flags.append("job_platform")
    if any(x in url_l for x in ["/careers", "/career", "/jobs", "/join-our-team"]):
        score += 20
        reasons.append("career_page")
        flags.append("career_page")

    # =========================
    # RECENT ACTIVITY SIGNALS
    # =========================
    recent_keywords = [
        "latest news",
        "news",
        "blog",
        "our blog",
        "announcements",
        "announcement",
        "press release",
        "new service",
        "new services",
        "now offering",
        "grand opening",
        "opening soon",
        "coming soon",
        "just launched",
        "recent post",
        "latest post",
        "updated",
        "what's new",
        "whats new"
    ]

    recent_hits = count_keyword_hits(html_l, recent_keywords, max_hits=4)

    if recent_hits >= 1:
        score += 12 + ((recent_hits - 1) * 6)
        reasons.append("recent_activity")
        flags.append("recent_activity")

    # tarih sinyali, hafif bonus
    if any(year in html_l for year in ["2026", "2025"]):
        score += 8
        reasons.append("fresh_year_signal")
        flags.append("fresh_year")

    # =========================
    # EXPANSION SIGNALS
    # =========================
    expansion_keywords = [
        "our locations",
        "locations",
        "multiple locations",
        "find a location",
        "visit our locations",
        "new location",
        "new office",
        "second location",
        "third location",
        "new branch",
        "branches",
        "now open in",
        "expanding",
        "expansion"
    ]

    expansion_hits = count_keyword_hits(html_l, expansion_keywords, max_hits=4)

    if expansion_hits >= 1:
        score += 20 + ((expansion_hits - 1) * 8)
        reasons.append("expansion_signal")
        flags.append("expansion")

    # linklerden location sinyali
    location_link_hits = 0
    for l in links:
        low = (l or "").lower()
        if any(x in low for x in ["/locations", "/location", "/branches", "/stores", "/offices"]):
            location_link_hits += 1

    if location_link_hits >= 1:
        score += min(location_link_hits * 10, 20)
        reasons.append("location_pages")
        flags.append("location_pages")

    # =========================
    # SOFT NEGATIVE SIGNALS
    # =========================
    stale_keywords = [
        "copyright 2021",
        "copyright 2020",
        "copyright 2019"
    ]

    if text_contains_any(html_l, stale_keywords):
        score -= 8
        reasons.append("stale_site")

    # clamp
    score = max(0, min(score, 100))

    return {
        "intent_score": score,
        "intent_reason": ",".join(dict.fromkeys(reasons)),
        "intent_flags": list(dict.fromkeys(flags)),
        "is_hiring": "hiring" in flags or "job_platform" in flags or "career_page" in flags,
        "has_recent_activity": "recent_activity" in flags or "fresh_year" in flags,
        "is_expanding": "expansion" in flags or "location_pages" in flags
    }








def score_niche_fit(item):
    name = (item.get("name") or "").lower()

    score = 0

    good_niches = [
        "dentist",
        "clinic",
        "barber",
        "salon",
        "spa",
        "restaurant",
        "cafe",
        "gym",
        "repair",
        "auto",
    ]

    for niche in good_niches:
        if niche in name:
            score += 20

    return score


def is_strong_business_website(url: str) -> bool:
    if not url:
        return False

    url = url.lower()

    bad = [
        "google.", "g.page",
        "facebook.", "instagram.",
        "yelp.", "tripadvisor.",
        "ubereats.", "doordash.",
        "grubhub.", "yemeksepeti.",
    ]

    if any(b in url for b in bad):
        return False

    from urllib.parse import urlparse
    domain = urlparse(url).netloc.replace("www.", "")

    # 🔥 kritik: domain çok kısa / saçma olmasın
    if len(domain) < 6:
        return False

    # 🔥 uzantı kontrol 
    
    valid_tlds = [".com", ".net", ".org", ".co", ".io"]
    if not any(domain.endswith(tld) for tld in valid_tlds):
        return False

    return True



def is_real_domain_candidate(url: str) -> bool:
    if not url:
        return False

    url = url.lower()

    bad = [
        "google.", "facebook.", "instagram.",
        "yelp.", "tripadvisor.",
        "ubereats.", "doordash.",
        "linkedin.", "twitter.", "x.com"
    ]

    if any(b in url for b in bad):
        return False

    return True

def is_real_business_website(url: str) -> bool:
    if not url:
        return False

    url = url.lower()

    bad_domains = [
        "google.com",
        "g.page",
        "facebook.com",
        "instagram.com",
        "yelp.com",
        "tripadvisor.com",
        "ubereats.com",
        "doordash.com",
        "grubhub.com",
        "yemeksepeti.com",
        "getir.com",
        "maps.google.com",
    ]

    if any(bad in url for bad in bad_domains):
        return False

    # domain al
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.replace("www.", "")

    # saçma domain filtre
    if len(domain.split(".")) < 2:
        return False

    return True