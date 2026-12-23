#!/usr/bin/env python3
"""ShareScope update.py の解析部分のテスト（ネットワークなし）。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import update  # noqa: E402


def main():
    months, series = update.parse_series(
        '"Date","Chrome","Safari"\n2026-10,54.34,23.19\n2026-11,55.43,24\n2026-12,58.55,\n'
    )
    assert months == ["2026-10", "2026-11", "2026-12"], months
    assert series["Chrome"] == [54.34, 55.43, 58.55]
    assert series["Safari"][2] is None

    label, items = update.parse_bar(
        '"Browser","Market Share Perc. (21 Dec 2026)"\n"Safari",23.68\n"Chrome",56.87\n'
    )
    assert "21 Dec 2026" in label
    assert items == [["Chrome", 56.87], ["Safari", 23.68]], items

    label, items = update.parse_bar('"Browser","Market Share Perc. (Nov 2026)"\n')
    assert items == []

    trimmed = update.trim_series(months, {"A": [1, 2, 3], "B": [9, 1, 1], "Other": [0, 0, 0]}, 1)
    assert set(trimmed) == {"A", "B", "Other"}

    url = update.build_url("browser", "japan", "all", "monthly",
                           update.date(2025, 12, 1), update.date(2026, 12, 1))
    assert "statType_hidden=browser" in url and "region_hidden=JP" in url
    url = update.build_url("device", "world", "all", "daily",
                           update.date(2026, 12, 21), update.date(2026, 12, 21), bar=True)
    assert "statType_hidden=mobile_vs_desktop" in url and "bar=1" in url

    print("test_update.py: OK")


if __name__ == "__main__":
    main()
