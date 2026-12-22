#!/usr/bin/env python3
"""期限演算：依組織章程範本第四條計算「自某日之翌日起若干日內」之末日。

可單獨執行，不需安裝套件：
    python deadline.py 2027-08-01 45
    python deadline.py 116-08-01 45 --holiday 116-09-15
    python deadline.py 116-05-18 40 --before        # 投票日四十日前

始日不計入；末日為星期六、星期日或以 --holiday 指定之放假日者，以其次一上班日代之。
國定假日每年由政府機關公告，本程式不內建，請自行查對後以 --holiday 指定。
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

WEEK = "一二三四五六日"


def parse_date(s: str) -> date:
    """接受西元（2027-08-01）或民國（116-08-01）。"""
    y, m, d = (int(x) for x in s.replace("/", "-").split("-"))
    return date(y + 1911 if y < 1911 else y, m, d)


def roc(d: date, week: bool = True) -> str:
    return f"{d.year - 1911}年{d.month}月{d.day}日" + (f"（星期{WEEK[d.weekday()]}）" if week else "")


def within(start: date, days: int, holidays: frozenset[date] = frozenset()) -> tuple[date, date]:
    """回傳（計算所得末日, 順延後末日）。"""
    raw = start + timedelta(days=days)
    end = raw
    while end.weekday() >= 5 or end in holidays:
        end += timedelta(days=1)
    return raw, end


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="deadline", description="計算法規期限之末日")
    ap.add_argument("start", help="事實發生日或收受日；西元或民國年均可，例如 2027-08-01、116-08-01")
    ap.add_argument("days", type=int, help="日數")
    ap.add_argument("--before", action="store_true", help="計算「某日若干日前」之最後一日，不順延")
    ap.add_argument("--holiday", nargs="*", default=[], help="放假日")
    ns = ap.parse_args(argv)
    try:
        start = parse_date(ns.start)
        holidays = frozenset(parse_date(h) for h in ns.holiday)
    except ValueError:
        ap.error("日期格式應為 2027-08-01 或 116-08-01")
    if ns.days < 1:
        ap.error("日數應為一以上")
    if ns.before:
        print(f"{roc(start)}之{ns.days}日前：最遲為{roc(start - timedelta(days=ns.days))}")
        return 0
    raw, end = within(start, ns.days, holidays)
    print(f"起算日：{roc(start + timedelta(days=1))}\n末　日：{roc(end)}" + (f"（原為{roc(raw)}，順延至次一上班日）" if raw != end else ""))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
