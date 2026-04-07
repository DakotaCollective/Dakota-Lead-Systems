# extraction.py

from helpers import clean_text, is_bad_website


def safe_text(locator):
    try:
        if locator.count() > 0:
            return clean_text(locator.first.inner_text())
    except:
        pass
    return None




def extract_name(page):
    selectors = [
        'h1',
        'h1 span',
        '[role="heading"]'
    ]

    for sel in selectors:
        try:
            el = page.locator(sel)
            text = safe_text(el)
            if text:
                return text
        except:
            pass

    return None


def extract_phone(page):
    selectors = [
        'button[data-item-id*="phone"]',
        'a[href^="tel:"]'
    ]

    for sel in selectors:
        try:
            el = page.locator(sel)
            if el.count() > 0:
                text = safe_text(el)
                if text:
                    return text
        except:
            pass

    return None


def extract_website(page):
    selectors = [
        'a[data-item-id="authority"]',
        'a[aria-label*="Website"]',
        'a[href^="http"]'
    ]

    for sel in selectors:
        try:
            el = page.locator(sel)
            if el.count() > 0:
                href = el.first.get_attribute("href")
                if href and not is_bad_website(href):
                    return href
        except:
            pass

    return None


def extract_address(page):
    selectors = [
        'button[data-item-id*="address"]',
        '[data-item-id="address"]',
        'div[role="region"] span'
    ]

    for sel in selectors:
        try:
            el = page.locator(sel)
            text = safe_text(el)
            if text:
                return text
        except:
            pass

    return None


def extract_rating(page):
    try:
        el = page.locator('[aria-label*="stars"]')
        if el.count() > 0:
            text = el.first.get_attribute("aria-label")
            return text
    except:
        pass
    return None


def extract_reviews(page):
    try:
        # 1. aria-label (en temiz)
        el = page.locator('[aria-label*="review"], [aria-label*="yorum"], [aria-label*="değerlendirme"]')
        if el.count() > 0:
            text = el.first.get_attribute("aria-label")
            return text

        # 2. text fallback (parantezli sayı)
        el = page.locator('span')
        count = el.count()

        for i in range(min(count, 50)):
            txt = el.nth(i).inner_text()

            if txt and "(" in txt and ")" in txt:
                return txt

        # 3. rating yanındaki sayı (çok güçlü fallback)
        el = page.locator('button[aria-label*="stars"]')
        if el.count() > 0:
            txt = el.first.get_attribute("aria-label")
            return txt

    except:
        pass

    return None