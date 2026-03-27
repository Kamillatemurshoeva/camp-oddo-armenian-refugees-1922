#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
import json
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import Select, WebDriverWait


LIST_URL = "https://webaram.com/en/biblio/identite/camp-oddo"
BASE = "https://webaram.com"

OUT_CSV = "camp_oddo_full.csv"
OUT_JSONL = "camp_oddo_full.jsonl"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; OpenDataArmenia/1.0)"
}

BASE_COLUMNS = [
    "serial_number",
    "last_name",
    "first_name",
    "age",
    "birth_place",
    "job",
    "gender",
    "arrival_date",
    "release_date",
    "details_url",
]


MONTHS = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
    "janvier": "01",
    "février": "02", "fevrier": "02",
    "mars": "03",
    "avril": "04",
    "mai": "05",
    "juin": "06",
    "juillet": "07",
    "août": "08", "aout": "08",
    "septembre": "09",
    "octobre": "10",
    "novembre": "11",
    "décembre": "12", "decembre": "12",
}


def clean_text(text: str) -> str:
    if text is None:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def slugify(text: str) -> str:
    text = clean_text(text).lower()
    text = text.replace("’", "'")
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def normalize_label(label: str) -> str:
    label = clean_text(label).rstrip(":")
    key = slugify(label)

    mapping = {
        "serial_number": "serial_number",
        "last_name": "last_name",
        "first_name": "first_name",
        "age": "age",
        "birth_place": "birth_place",
        "job": "job",
        "gender": "gender",
        "arrival_date": "arrival_date",
        "release_date": "release_date",
        # common detail-page variants
        "arrival": "arrival_date",
        "date_of_arrival": "arrival_date",
        "release": "release_date",
        "date_of_release": "release_date",
        "place_of_birth": "birth_place",
        "profession": "job",
    }
    return mapping.get(key, key)


def standardize_date(text: str) -> str:
    text = clean_text(text)
    if not text:
        return ""

    text = text.replace("–", "-").replace("—", "-")

    # DD.MM.YYYY / DD-MM-YYYY / DD/MM/YYYY
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text)
    if m:
        d, mth, y = m.groups()
        return f"{d.zfill(2)}.{mth.zfill(2)}.{y}"

    # YYYY-MM-DD / YYYY/MM/DD / YYYY.MM.DD
    m = re.fullmatch(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", text)
    if m:
        y, mth, d = m.groups()
        return f"{d.zfill(2)}.{mth.zfill(2)}.{y}"

    # Month DD, YYYY
    m = re.fullmatch(r"([A-Za-zÀ-ÿ]+)\s+(\d{1,2}),\s*(\d{4})", text)
    if m:
        month_name, d, y = m.groups()
        month = MONTHS.get(month_name.lower(), "")
        if month:
            return f"{d.zfill(2)}.{month}.{y}"

    # DD Month YYYY
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-zÀ-ÿ]+)\s+(\d{4})", text)
    if m:
        d, month_name, y = m.groups()
        month = MONTHS.get(month_name.lower(), "")
        if month:
            return f"{d.zfill(2)}.{month}.{y}"

    # incomplete date like "29, 1919" -> keep original, do not invent month
    return text


def get_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=2200,2600")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    return webdriver.Chrome(options=options)


def wait_for_rows(driver):
    WebDriverWait(driver, 30).until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "table tbody tr")) > 0
    )


def set_page_length(driver):
    try:
        select_el = driver.find_element(By.TAG_NAME, "select")
        select = Select(select_el)

        for value in ["100", "-1"]:
            try:
                select.select_by_value(value)
                time.sleep(2)
                return
            except Exception:
                pass

        for opt in select.options:
            txt = clean_text(opt.text).lower()
            if "100" in txt or "all" in txt:
                opt.click()
                time.sleep(2)
                return
    except Exception:
        pass


def get_table_signature(driver) -> str:
    soup = BeautifulSoup(driver.page_source, "html.parser")
    tbody = soup.select_one("table tbody")
    return clean_text(tbody.get_text(" ", strip=True) if tbody else "")


def extract_rows_from_page(driver):
    soup = BeautifulSoup(driver.page_source, "html.parser")
    out = []

    for tr in soup.select("table tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 10:
            continue

        vals = [clean_text(td.get_text(" ", strip=True)) for td in tds[:9]]

        action_link = tds[-1].find("a", href=True)
        details_url = urljoin(BASE, action_link["href"]) if action_link else ""

        row = {
            "serial_number": vals[0],
            "last_name": vals[1],
            "first_name": vals[2],
            "age": vals[3],
            "birth_place": vals[4],
            "job": vals[5],
            "gender": vals[6],
            "arrival_date": standardize_date(vals[7]),
            "release_date": standardize_date(vals[8]),
            "details_url": details_url,
        }
        out.append(row)

    return out


def click_next(driver, old_signature: str) -> bool:
    try:
        next_btn = driver.find_element(By.CSS_SELECTOR, ".paginate_button.next")
    except Exception:
        return False

    if "disabled" in (next_btn.get_attribute("class") or "").lower():
        return False

    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
    time.sleep(0.2)

    try:
        driver.execute_script("arguments[0].click();", next_btn)
    except Exception:
        try:
            next_btn.click()
        except Exception:
            return False

    try:
        WebDriverWait(driver, 20).until(
            lambda d: get_table_signature(d) != old_signature
        )
        time.sleep(1.0)
        return True
    except TimeoutException:
        return False


def scrape_listing():
    driver = get_driver()
    try:
        driver.get(LIST_URL)
        wait_for_rows(driver)
        set_page_length(driver)
        wait_for_rows(driver)

        all_rows = []
        seen = set()
        page_num = 1

        while True:
            signature = get_table_signature(driver)
            page_rows = extract_rows_from_page(driver)
            print(f"Page {page_num}: {len(page_rows)} rows")

            for row in page_rows:
                key = (
                    row["serial_number"],
                    row["last_name"],
                    row["first_name"],
                    row["age"],
                    row["birth_place"],
                    row["job"],
                    row["gender"],
                    row["arrival_date"],
                    row["release_date"],
                    row["details_url"],
                )
                if key not in seen:
                    seen.add(key)
                    all_rows.append(row)

            if not click_next(driver, signature):
                break
            page_num += 1

        return all_rows
    finally:
        driver.quit()


def fetch_detail_html(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.text


def parse_detail_pairs(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    data = {}

    # 1) dl dt/dd
    for dl in soup.find_all("dl"):
        dts = dl.find_all("dt")
        dds = dl.find_all("dd")
        for dt, dd in zip(dts, dds):
            key = normalize_label(dt.get_text(" ", strip=True))
            val = clean_text(dd.get_text(" ", strip=True))
            if key and val:
                data[key] = val

    # 2) table rows
    for tr in soup.find_all("tr"):
        cells = tr.find_all(["th", "td"])
        if len(cells) >= 2:
            label = normalize_label(cells[0].get_text(" ", strip=True))
            value = clean_text(cells[1].get_text(" ", strip=True))
            if label and value:
                data[label] = value

    # 3) generic "Label: Value" blocks
    texts = [
        clean_text(x.get_text(" ", strip=True))
        for x in soup.find_all(["p", "div", "li"])
    ]
    for text in texts:
        m = re.match(r"^([^:]{2,60}):\s*(.+)$", text)
        if m:
            key = normalize_label(m.group(1))
            val = clean_text(m.group(2))
            if key and val and key not in data:
                data[key] = val

    # normalize dates if present
    if "arrival_date" in data:
        data["arrival_date"] = standardize_date(data["arrival_date"])
    if "release_date" in data:
        data["release_date"] = standardize_date(data["release_date"])

    return data


def enrich_with_details(rows):
    extra_columns = set()
    enriched = []

    for i, row in enumerate(rows, start=1):
        merged = dict(row)
        url = row.get("details_url", "")

        if url:
            try:
                html = fetch_detail_html(url)
                details = parse_detail_pairs(html)

                # overwrite incomplete table dates with detail-page dates if available
                if details.get("arrival_date"):
                    merged["arrival_date"] = details["arrival_date"]
                if details.get("release_date"):
                    merged["release_date"] = details["release_date"]

                # merge all other detail fields except duplicated ones
                for k, v in details.items():
                    if k not in merged and v:
                        merged[k] = v
                        extra_columns.add(k)
            except Exception as e:
                print(f"Detail fetch failed for {url}: {e}")

        enriched.append(merged)

        if i % 25 == 0:
            print(f"Details scraped: {i}/{len(rows)}")

        time.sleep(0.2)

    final_columns = BASE_COLUMNS + sorted(c for c in extra_columns if c not in BASE_COLUMNS)
    return enriched, final_columns


def save_csv(path: str, rows: list, columns: list):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def save_jsonl(path: str, rows: list, columns: list):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            ordered = {col: row.get(col, "") for col in columns}
            f.write(json.dumps(ordered, ensure_ascii=False) + "\n")


def main():
    rows = scrape_listing()
    if not rows:
        raise RuntimeError("No rows scraped from listing page.")

    full_rows, columns = enrich_with_details(rows)

    save_csv(OUT_CSV, full_rows, columns)
    save_jsonl(OUT_JSONL, full_rows, columns)

    print(f"Saved {len(full_rows)} rows to {OUT_CSV}")
    print(f"Saved {len(full_rows)} rows to {OUT_JSONL}")


if __name__ == "__main__":
    main()