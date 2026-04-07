# storage.py

from time import time

import pandas as pd
import os
from config import WRITE_DUPLICATES

FILE_NAME = "leads.xlsx"


def load_existing_keys():
    if not os.path.exists(FILE_NAME):
        return set()

    try:
        df = pd.read_excel(FILE_NAME)

        keys = set()

        for _, row in df.iterrows():
            key = str(
                row.get("Phone")
                or row.get("Website")
                or row.get("Company Name")
            ).strip().lower()

            if key:
                keys.add(key)

        print(f"📦 Mevcut kayıt: {len(keys)}")

        return keys

    except Exception as e:
        print("Excel okuma hatası:", e)
        return set()




def save_leads(leads):

    if not leads:
        print("Kayıt yok")
        return

    existing_keys = set()

    # 🔥 ESKİ VERİYİ OKU
    if not WRITE_DUPLICATES and os.path.exists(FILE_NAME):
        try:
            old_df = pd.read_excel(FILE_NAME)

            for _, row in old_df.iterrows():
                key = str(
                    row.get("Phone")
                    or row.get("Website")
                    or row.get("Company Name")
                ).strip().lower()

                if key:
                    existing_keys.add(key)

        except Exception as e:
            print("Eski veri okunamadı:", e)

    # 🔥 YENİ LEADLERİ FİLTRELE
    filtered = []

    for item in leads:
        key = str(
            item.get("phone")
            or item.get("website")
            or item.get("name")
            or ""
        ).strip().lower()

        if not WRITE_DUPLICATES:
            if key in existing_keys:
                print("⛔ EXCEL DUPLICATE SKIP:", item.get("name"))
                continue

        filtered.append(item)
        existing_keys.add(key)

    if not filtered:
        print("⚠️ Yazılacak yeni lead yok")
        return

    # 🔥 DATAFRAME
    df = pd.DataFrame(filtered)

    columns = [
        "name", "phone", "email", "website",
        "address", "city", "country",
        "rating", "reviews", "instagram",
        "source", "url",
        "email_status", "email_score", "email_reason",
        "intent_score", "intent_reason", "intent_flags",
        "is_hiring", "has_recent_activity", "is_expanding",
        "lead_temperature",
        "has_ai",
    ]

    for col in columns:
        if col not in df:
            df[col] = ""

    df = df[columns]

    df.columns = [
        "Company Name",
        "Phone",
        "Email",
        "Website",
        "Address",
        "City",
        "Country",
        "Rating",
        "Reviews",
        "Instagram",
        "Source",
        "Maps URL",
        "Email Status",
        "Email Score",
        "Email Reason",
        "Intent Score",
        "Intent Reason",
        "Intent Flags",
        "Is Hiring",
        "Has Recent Activity",
        "Is Expanding",
        "Lead Temperature",
        "Has AI"
    ]

    # 🔥 OVERWRITE
    if os.path.exists(FILE_NAME):
        backup = FILE_NAME.replace(".xlsx", "_backup.xlsx")

        import time

        if os.path.exists(backup):
            try:
                os.remove(backup)
            except Exception as e:
                print("⚠️ Backup silinemedi (kilitli olabilir):", e)
                backup = f"leads_backup_{int(time.time())}.xlsx"

        os.rename(FILE_NAME, backup)

    df.to_excel(FILE_NAME, index=False)

    print("✅ Excel yazıldı:", len(df))
