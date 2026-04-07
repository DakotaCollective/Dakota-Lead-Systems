def apply_filters(lead: dict, config: dict = None):
    """
    Production-level filter system

    Returns:
        (bool, reason)
    """

    if not lead:
        return False, "no_lead"

    f = config or {}

    # SAFE DEFAULTS
    require_phone = f.get("require_phone", False)
    require_email = f.get("require_email", False)
    require_instagram = f.get("require_instagram", False)

    website_mode = f.get("website_mode", "any")  # any / only_with / only_without

    min_rating = f.get("min_rating", 0)
    max_rating = f.get("max_rating", 5)

    min_reviews = f.get("min_reviews", 0)
    max_reviews = f.get("max_reviews", 999999)

    country_filter = f.get("country")
    city_filter = f.get("city")

    # DATA
    phone = lead.get("phone")
    email = lead.get("email")
    instagram = lead.get("instagram")
    website = lead.get("website")

    rating = lead.get("rating")
    reviews = lead.get("reviews")

    country = (lead.get("country") or "").lower()
    city = (lead.get("city") or "").lower()

    # =========================================================
    # HARD FILTERS
    # =========================================================

    if require_phone and not phone:
        return False, "missing_phone"

    if require_email and not email:
        return False, "missing_email"

    if require_instagram and not instagram:
        return False, "missing_instagram"

    # =========================================================
    # WEBSITE MODE
    # =========================================================

    if website_mode == "only_with" and not website:
        return False, "no_website"

    if website_mode == "only_without" and website:
        return False, "has_website"

    # =========================================================
    # RATING FILTER
    # =========================================================

    if rating is not None:
        if rating < min_rating:
            return False, "low_rating"
        if rating > max_rating:
            return False, "high_rating"

    # =========================================================
    # REVIEW FILTER
    # =========================================================

    if reviews is None:
        reviews = 0
    if reviews < min_reviews:
        return False, "low_reviews"

    if reviews > max_reviews:
        return False, "high_reviews"

    # =========================================================
    # LOCATION FILTER
    # =========================================================

    if country_filter:
        if country_filter.lower() not in country:
            return False, "country_mismatch"

    if city_filter:
        if city_filter.lower() not in city:
            return False, "city_mismatch"

    # =========================================================
    # PASSED
    # =========================================================

    return True, "ok"