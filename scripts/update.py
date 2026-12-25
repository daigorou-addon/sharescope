#!/usr/bin/env python3
"""ShareScope data updater.

Fetches StatCounter Global Stats CSV downloads (CC BY-SA 3.0) and writes
data/latest.json.

- Monthly series: last 14 months (13 complete months + current month to date)
  for every category / region / device combination. The site ranks by the
  latest complete month and compares with the month before it.
- Daily flash: the latest available single day (bar chart CSV), all devices
  only. StatCounter revises recent figures, so the daily numbers are
  provisional.

No API key is needed. One run makes about 44 small CSV requests.
"""
import csv
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

BASE = "https://gs.statcounter.com"
UA = "ShareScope/1.0 (+https://daigorou-addon.github.io/sharescope/)"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "latest.json")

# key -> (url slug, statType_hidden, statType label)
CATEGORIES = {
    "browser": ("browser-market-share", "browser", "Browser"),
    "os": ("os-market-share", "os_combined", "Operating System"),
    "search": ("search-engine-market-share", "search_engine", "Search Engine"),
    "social": ("social-media-stats", "social_media", "Social Media"),
    "vendor": ("vendor-market-share", "vendor", "Vendor"),
    "device": ("platform-market-share", "mobile_vs_desktop", "Platform"),
}
# device category itself has no device split
DEVICE_CATEGORIES = [k for k in CATEGORIES if k != "device"]
REGIONS = {
    "japan": ("japan", "JP", "Japan"),
    "world": ("worldwide", "ww", "Worldwide"),
}
DEVICES = {
    "all": ("all", "Desktop, Mobile & Tablet"),
    "desktop": ("desktop", "Desktop"),
    "mobile": ("mobile", "Mobile"),
}
MAX_ITEMS = 25

# StatCounter still calls it "Twitter"; the current name is X.
RENAME = {"Twitter": "X(Twitter)", "X": "X(Twitter)", "X (Twitter)": "X(Twitter)"}


def rename(name):
    return RENAME.get(name, name)


def fetch_csv(url, expected_header=None, attempts=5):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    last = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                text = res.read().decode("utf-8", "replace")
            stripped = text.lstrip("\ufeff \t\r\n")
            if not stripped:
                last = ValueError("empty response")
            elif stripped.lower().startswith(("<!doctype", "<html")):
                # StatCounter sometimes returns an HTML error / block page
                # with HTTP 200 instead of CSV. Treat it as transient.
                last = ValueError("HTML response instead of CSV")
            elif expected_header is not None:
                rows = list(csv.reader(io.StringIO(text)))
                header = rows[0][0].strip() if rows and rows[0] else ""
                if header == expected_header:
                    return text
                last = ValueError(
                    f"unexpected CSV header: {header!r} (expected {expected_header!r})"
                )
            else:
                return text
        except Exception as exc:  # retry transient failures
            last = exc
        if attempt < attempts - 1:
            time.sleep((2, 5, 10, 20)[min(attempt, 3)])
    raise RuntimeError(f"fetch failed: {url}: {last}")


def build_url(cat, region, device, granularity, start, end, bar=False):
    slug, hidden, label = CATEGORIES[cat]
    region_slug, region_code, region_name = REGIONS[region]
    device_slug, device_name = DEVICES[device]
    params = {
        "device": device_name,
        "device_hidden": device_slug,
        "statType_hidden": hidden,
        "region_hidden": region_code,
        "granularity": granularity,
        "statType": label,
        "region": region_name,
        "csv": 1,
        "fromMonthYear": start.strftime("%Y-%m"),
        "toMonthYear": end.strftime("%Y-%m"),
    }
    if bar:
        params["bar"] = 1
    if granularity == "daily":
        params["fromInt"] = start.strftime("%Y%m%d")
        params["toInt"] = end.strftime("%Y%m%d")
        params["fromDay"] = start.day
        params["toDay"] = end.day
    else:
        params["fromInt"] = start.strftime("%Y%m")
        params["toInt"] = end.strftime("%Y%m")
    query = urllib.parse.urlencode(params)
    return f"{BASE}/{slug}/{device_slug}/{region_slug}/chart.php?{query}"


def parse_series(text):
    """Line-chart CSV -> (months, {name: [values]}) with None for blanks."""
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 2 or not rows[0] or rows[0][0] != "Date":
        raise ValueError(f"unexpected series CSV header: {rows[:1]}")
    names = rows[0][1:]
    months = []
    series = {}
    for row in rows[1:]:
        if not row or not row[0].strip():
            continue
        months.append(row[0].strip())
        idx = len(months) - 1
        for i, name in enumerate(names, start=1):
            if not name:
                continue
            key = rename(name)
            if key not in series:
                series[key] = [None] * idx
            raw = row[i].strip() if i < len(row) else ""
            try:
                value = float(raw)
            except ValueError:
                value = None
            if len(series[key]) == idx:
                series[key].append(value)
            elif value is not None:
                prev = series[key][idx]
                series[key][idx] = value if prev is None else prev + value
    if not months:
        raise ValueError("series CSV has no data rows")
    return months, series


def parse_bar(text):
    """Bar-chart CSV -> (label, [[name, value], ...]) sorted desc."""
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 2:
        return "", []
    label = rows[0][1] if len(rows[0]) > 1 else ""
    totals = {}
    for row in rows[1:]:
        if len(row) < 2 or not row[0].strip():
            continue
        try:
            name = rename(row[0].strip())
            totals[name] = totals.get(name, 0.0) + float(row[1])
        except ValueError:
            continue
    items = [[name, value] for name, value in totals.items()]
    items.sort(key=lambda x: -x[1])
    return label, items


def trim_series(months, series, rank_index):
    """Keep the top MAX_ITEMS by the ranking month (Other always kept)."""
    def score(name):
        vals = [v for v in series[name] if v is not None]
        at_rank = series[name][rank_index] if rank_index < len(series[name]) else None
        return (at_rank if at_rank is not None else -1, max(vals) if vals else -1)
    names = sorted(series, key=score, reverse=True)
    keep = names[:MAX_ITEMS]
    if "Other" in series and "Other" not in keep:
        keep.append("Other")
    return {name: series[name] for name in keep}


def month_add(d, delta):
    y = d.year + (d.month - 1 + delta) // 12
    m = (d.month - 1 + delta) % 12 + 1
    return date(y, m, 1)


def main():
    today = datetime.now(timezone.utc).date()
    start = month_add(today, -13)
    monthly = {}
    months_ref = None
    for cat in CATEGORIES:
        monthly[cat] = {}
        devices = DEVICES if cat in DEVICE_CATEGORIES else {"all": DEVICES["all"]}
        for region in REGIONS:
            monthly[cat][region] = {}
            for device in devices:
                url = build_url(cat, region, device, "monthly", start, today)
                months, series = parse_series(fetch_csv(url, expected_header="Date"))
                if months_ref is None:
                    months_ref = months
                # rank by latest complete month = second last row when the
                # current (partial) month is present
                rank_index = len(months) - 2 if months[-1] == today.strftime("%Y-%m") else len(months) - 1
                monthly[cat][region][device] = trim_series(months, series, rank_index)
                print(f"monthly {cat}/{region}/{device}: {len(months)} months, "
                      f"{len(monthly[cat][region][device])} items")
                time.sleep(0.3)

    months = months_ref
    current = today.strftime("%Y-%m")
    complete = months[-2] if months and months[-1] == current else months[-1]
    prev = months[months.index(complete) - 1]

    # Daily flash: latest available day, all devices only.
    daily = {}
    daily_date = None
    for cat in CATEGORIES:
        daily[cat] = {}
        for region in REGIONS:
            items = []
            label = ""
            for back in range(1, 6):
                day = today - timedelta(days=back)
                url = build_url(cat, region, "all", "daily", day, day, bar=True)
                try:
                    label, items = parse_bar(fetch_csv(url, expected_header=CATEGORIES[cat][2], attempts=2))
                except Exception as exc:
                    print(f"daily {cat}/{region} {day}: {exc}", file=sys.stderr)
                    items = []
                if items:
                    # header looks like "Market Share Perc. (21 Dec 2026)"
                    if daily_date is None and "(" in label:
                        daily_date = label[label.index("(") + 1:].rstrip(")")
                    break
                time.sleep(0.3)
            daily[cat][region] = items[:MAX_ITEMS]
            print(f"daily {cat}/{region}: {len(daily[cat][region])} items ({label})")
            time.sleep(0.3)

    if not monthly["browser"]["japan"]["all"]:
        raise RuntimeError("browser/japan monthly series is empty; not writing")

    data = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "StatCounter Global Stats",
        "license": "CC BY-SA 3.0",
        "months": months,
        "complete_month": complete,
        "prev_month": prev,
        "current_month": current if months and months[-1] == current else None,
        "monthly": monthly,
        "daily_date": daily_date,
        "daily": daily,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    os.replace(tmp, OUT)
    print(f"wrote {OUT} ({os.path.getsize(OUT)} bytes), complete={complete} prev={prev} daily={daily_date}")


if __name__ == "__main__":
    main()
