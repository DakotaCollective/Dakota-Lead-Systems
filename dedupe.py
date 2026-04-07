# dedupe.py


def dedupe(leads: list[dict]) -> list[dict]:
    seen = set()
    clean = []

    for lead in leads:
        key = (
            lead.get("phone")
            or lead.get("website")
            or lead.get("name")
        )

        if not key:
            continue

        key = str(key).strip().lower()

        if key not in seen:
            seen.add(key)
            clean.append(lead)

    return clean