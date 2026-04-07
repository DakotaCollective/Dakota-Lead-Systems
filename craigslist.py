import re
from urllib.parse import quote


def scrape_craigslist(page, query, max_leads, city):
    leads = []

    q = quote(query)
    url = f"https://{city}.craigslist.org/search/wan?query={q}"

    print("\n=== CRAIGSLIST ===")
    print("CITY:", city)
    print("QUERY:", query)
    print("URL:", url)

    # sayfa aç
    page.goto(url, timeout=60000)
    page.wait_for_timeout(3000)

    # scroll → sonuçları zorla yüklet
    page.mouse.wheel(0, 4000)
    page.wait_for_timeout(2000)
    page.mouse.wheel(0, 4000)
    page.wait_for_timeout(2000)

    # sayfa dolana kadar bekle
    for _ in range(5):
        total = page.locator("a").count()
        print("Toplam <a>:", total)

        if total > 50:
            break

        print("⏳ Loading...")
        page.wait_for_timeout(2000)

    # 🔥 tüm ilan linklerini çek
    anchors = page.locator("a")
    links = []

    for i in range(anchors.count()):
        try:
            href = anchors.nth(i).get_attribute("href")

            if href and "/d/" in href:
                # relative → absolute
                if href.startswith("/"):
                    href = f"https://{city}.craigslist.org" + href

                links.append(href)

        except:
            continue

    # duplicate temizle
    links = list(set(links))

    print("Bulunan ilan:", len(links))

    if len(links) == 0:
        print("❌ Hiç ilan yok")
        return []

    # 🔥 ilanları tek tek aç
    for href in links:

        if len(leads) >= max_leads:
            break

        try:
            print("OPENING:", href)

            post_page = page.context.new_page()
            post_page.goto(href, timeout=60000)
            post_page.wait_for_timeout(3000)

            html = post_page.content().lower()

            # ❌ job / hiring
            if any(x in html for x in [
                "job", "hiring", "full-time", "experience required"
            ]):
                post_page.close()
                continue

            # ❌ hizmet satanlar
            if any(x in html for x in [
                "i offer", "my services", "we provide",
                "call us", "licensed", "insured"
            ]):
                post_page.close()
                continue

            # ✅ müşteri intent
            if not any(x in html for x in [
                "need", "looking", "help", "someone", "anyone"
            ]):
                post_page.close()
                continue

            # ✅ plumber / problem filter
            if not any(x in html for x in [
                "plumb", "pipe", "leak", "water", "drain"
            ]):
                post_page.close()
                continue

            # 🧠 name (title'dan)
            title_match = re.search(r"<title>(.*?)</title>", html)
            name = title_match.group(1).strip() if title_match else None

            # 📧 email
            emails = re.findall(
                r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
                html
            )

            mailto = re.findall(r"mailto:(.*?)\"", html)
            if mailto:
                emails.extend(mailto)

            # 📞 phone
            phones = re.findall(
                r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
                html
            )

            lead = {
                "source": "craigslist",
                "name": name,
                "url": href,
                "email": emails[0] if emails else None,
                "phone": phones[0] if phones else None,
                "text": html[:200]
            }

            print("🔥 LEAD:", lead["phone"], "|", lead["email"])

            leads.append(lead)

            post_page.close()

        except Exception as e:
            print("ERROR:", e)
            continue

    print("Toplam Craigslist lead:", len(leads))

    return leads