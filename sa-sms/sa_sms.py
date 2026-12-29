#!/usr/bin/env python3
"""SA SMS — استعراض قائمة الأرقام العامة ونشاطها فقط."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html import unescape
from urllib.request import Request, urlopen
from urllib.error import URLError

SOURCE = "https://receive-smss.live/sms/sa"

@dataclass(frozen=True)
class Number:
    number: str
    last_activity: str | None
    count_24h: int | None

def parse_numbers(page: str) -> list[Number]:
    found = {}
    for chunk in page.split("<li data-number-card=")[1:]:
        chunk = chunk.split("</li>", 1)[0]
        number = re.search(r'href="/sms/sa/(9665\d{8})"', chunk)
        if not number:
            continue
        digits = number.group(1)
        activity = re.search(r'<time[^>]*>([^<]*)</time>', chunk)
        count = re.search(r'data-sms-observed-24h="(\d+)"', chunk)
        found[digits] = Number(
            number="+" + digits,
            last_activity=unescape(activity.group(1)).strip() if activity else None,
            count_24h=int(count.group(1)) if count else None,
        )
    return list(found.values())

def get_numbers(timeout: float = 15) -> list[Number]:
    req = Request(SOURCE, headers={"User-Agent": "SA-SMS-Directory/1.0"})
    with urlopen(req, timeout=timeout) as response:
        page = response.read(3_000_000).decode("utf-8", "replace")
    if "data-number-card" not in page:
        raise ValueError("تعذر التعرف على القائمة: قد تكون غير متاحة أو تغير تصميم المصدر.")
    return parse_numbers(page)

def main() -> int:
    parser = argparse.ArgumentParser(description="دليل الأرقام السعودية العامة")
    parser.add_argument("command", nargs="?", default="numbers", choices=["numbers"])
    parser.add_argument("--json", action="store_true", help="إخراج JSON")
    parser.add_argument("--search", default="", help="البحث بجزء من الرقم")
    parser.add_argument("--sort", choices=["number", "activity"], default="number")
    parser.add_argument("--limit", type=int, default=0, help="الحد الأقصى للنتائج")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit يجب أن يكون صفرًا أو عددًا موجبًا")
    try:
        rows = get_numbers()
        query = re.sub(r"\D", "", args.search)
        if query:
            rows = [row for row in rows if query in row.number]
        if args.sort == "activity":
            rows.sort(key=lambda row: (-(row.count_24h or 0), row.number))
        else:
            rows.sort(key=lambda row: row.number)
        if args.limit:
            rows = rows[:args.limit]
        if args.json:
            print(json.dumps([asdict(row) for row in rows], ensure_ascii=False, indent=2))
        else:
            print("SA SMS | دليل الأرقام السعودية")
            print(f"عدد النتائج: {len(rows)}")
            print("-" * 48)
            for row in rows:
                count = row.count_24h if row.count_24h is not None else "—"
                print(f"{row.number} | نشاط 24 ساعة: {count} | {row.last_activity or '—'}")
            if not rows:
                print("لا توجد نتائج مطابقة.")
        return 0
    except (URLError, OSError, ValueError) as error:
        print(f"خطأ في تحديث القائمة: {error}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
