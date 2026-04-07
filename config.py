# config.py

from typing import Any



    
WORKER_COUNT = 2
EMAIL_WORKER_COUNT = 2

MAX_LEADS = 10000
MIN_DELAY = 0.25
MAX_DELAY = 0.8

SCROLL_STEPS_MIN = 4
SCROLL_STEPS_MAX = 12

SCROLL_PAUSE_MIN = 250
SCROLL_PAUSE_MAX = 700
OUTPUT_FILE = "leads.xlsx"

SKIP_WEBSITE_SEARCH_IF_FILTERED = True

ENRICH_FROM_WEBSITE = True
WEBSITE_TIMEOUT = 8

FILTERS = {
    # zorunlulukla
    "require_phone": True,
    "require_email": True,
    "require_instagram": False,

    # website_mode:
    # "any"          -> fark etmez
    # "only_with"    -> sadece website olanlar
    # "only_without" -> sadece website olmayanlar
    "website_mode": "any",

    # rating/reviews
    "min_rating": 0,
    "max_rating": 5,
    "min_reviews": 0,
    "max_reviews": 50,

    # location
    "country": None,
    "city": None
}

SOURCES = ["maps"]
#yellopages#
#maps#

USE_BIZ_SCORE_FILTER = False

BIZ_SCORE_MIN = 20

USE_INTENT_OVERRIDE = False
INTENT_OVERRIDE_MIN = 40


# 🔥 MULTI CITY SYSTEM
CITIES = [
    "houston",
    "sanantonio",
    "dallas",
]

# 🔥 DAHA GERÇEK QUERYLER
SEARCH_QUERIES = [ "freelance web designer London UK",
"small web design company London UK",
"wordpress developer London UK",
"freelance web designer Bangalore India",
"small web design company Bangalore India",
"wordpress developer Bangalore India",
"freelance web designer Karachi Pakistan",
"small web design company Karachi Pakistan",
"wordpress developer Karachi Pakistan"
]

TARGET_LEADS = 100
MAX_TOTAL_ATTEMPTS = 200
MAX_QUERY_EXPANSION = 4
ALLOW_DUPLICATES = True
WRITE_DUPLICATES = True


# 🔥 HER QUERY KAÇ LEAD
MAX_LEADS_PER_QUERY = 100

# 🔥 TOTAL LIMIT (optional)
MAX_TOTAL_LEADS = 100

GOOGLE_WORKER_COUNT = 2
PLACE_PAGE_TIMEOUT = 12000
MAPS_SEARCH_TIMEOUT = 18000
GOOGLE_SEARCH_TIMEOUT = 12000