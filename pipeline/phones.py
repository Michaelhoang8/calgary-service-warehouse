"""Phone line review: how long callers wait, when they give up, what to expect next and how many agents it takes.

Input is the City's daily record for the main 311 queue. The queue formulas are Erlang C (nobody hangs up)
and Erlang A (callers hang up at a steady rate while they wait).
"""

import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from .source import ROOT

SOURCE = ROOT / "data/phones/calgary-311-calls.csv.gz"


def read():
    with gzip.open(SOURCE, "rt", encoding="utf-8") as fh:
        return [{"date": date.fromisoformat(r["date"]), **{k: int(r[k]) for k in ("offered", "answered", "abandoned")},
                 "wait": int(r["average_wait_seconds"])} for r in csv.DictReader(fh)]


def erlang_c(calls_per_hour, handle_seconds, agents, target_seconds=20):
    """Chance of waiting, average wait and share answered in time when nobody hangs up."""
    load = calls_per_hour * handle_seconds / 3600
    if agents <= load:
        return {"waits": 1.0, "wait": math.inf, "in_time": 0.0}
    blocked = 1.0
    for n in range(1, agents + 1):
        blocked = load * blocked / (n + load * blocked)
    waits = blocked / (1 - load / agents * (1 - blocked))
    spare = (agents - load) / handle_seconds
    return {"waits": waits, "wait": waits / spare, "in_time": 1 - waits * math.exp(-spare * target_seconds)}


def erlang_a(calls_per_hour, handle_seconds, agents, patience_seconds):
    """Share who give up and average wait when callers stay `patience_seconds` on average before hanging up."""
    arrive, serve, quit_ = calls_per_hour / 3600, 1 / handle_seconds, 1 / patience_seconds
    weight, total, queue = 1.0, 1.0, 0.0
    # Work outward from a full floor so large agent counts never overflow.
    below = 1.0
    for n in range(agents, 0, -1):
        below *= n * serve / arrive
        total += below
        if below < 1e-15:
            break
    k = 0
    while True:
        k += 1
        weight *= arrive / (agents * serve + k * quit_)
        total += weight
        queue += k * weight
        if weight * k < 1e-12 * total and k > arrive / quit_:
            break
    waiting = queue / total
    return {"gave_up": waiting * quit_ / arrive, "wait": waiting / arrive}


def agents_for(calls_per_hour, handle_seconds, patience_seconds, most_giving_up):
    """Fewest agents that keep the share giving up at or under a limit."""
    if calls_per_hour <= 0:
        return 0
    low, high = 1, max(2, math.ceil(calls_per_hour * handle_seconds / 3600 * 2) + 10)
    while low < high:
        mid = (low + high) // 2
        if erlang_a(calls_per_hour, handle_seconds, mid, patience_seconds)["gave_up"] <= most_giving_up:
            high = mid
        else:
            low = mid + 1
    return low


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    return date(year, (h + m - 7 * n + 114) // 31, (h + m - 7 * n + 114) % 31 + 1)


def holidays(year):
    """Alberta general holidays, plus Boxing Day and the August civic holiday, on the day offices close."""
    def nth(month, weekday, n):
        d = date(year, month, 1)
        return d + timedelta((weekday - d.weekday()) % 7 + 7 * (n - 1))
    victoria = date(year, 5, 24)
    while victoria.weekday():
        victoria -= timedelta(1)
    days = {date(year, 1, 1), nth(2, 0, 3), easter(year) - timedelta(2), victoria, date(year, 7, 1), nth(8, 0, 1), nth(9, 0, 1),
            nth(10, 0, 2), date(year, 11, 11), date(year, 12, 25), date(year, 12, 26)}
    return days | ({date(year, 9, 30)} if year >= 2021 else set())


def forecast(history, origin, days):
    """Expected calls per day after `origin`, using only what was known by then.

    Season comes from the two years before; the current level from the last eight weeks. Holidays behave like
    themselves, not like the weekday they fall on.
    """
    known = {r["date"]: r["offered"] for r in history if r["date"] <= origin}
    off = {d for y in range(origin.year - 3, origin.year + 2) for d in holidays(y)}
    week = {d: v for d, v in known.items() if d > origin - timedelta(730) and d not in off}
    middle = median(week.values())
    by_day = {w: median([v for d, v in week.items() if d.weekday() == w]) / middle for w in range(7)}
    season = {}
    for m in range(1, 13):
        ratio = [v / (middle * by_day[d.weekday()]) for d, v in week.items() if d.month == m]
        season[m] = median(ratio) if ratio else 1.0

    def shape(d):
        # Blend neighbouring months so the first of the month is not a cliff.
        lean = (d.day - 15) / 30
        other = (d.month % 12) + 1 if lean > 0 else (d.month - 2) % 12 + 1
        return by_day[d.weekday()] * (season[d.month] * (1 - abs(lean)) + season[other] * abs(lean))
    recent = [v / (middle * shape(d)) for d, v in week.items() if d > origin - timedelta(56)]
    level = median(recent) if recent else 1.0
    closed = [v / (middle * season[d.month]) for d, v in known.items() if d in off and d > origin - timedelta(1095)]
    closed_level = median(closed) if closed else min(by_day.values())
    out = {}
    for i in range(1, days + 1):
        d = origin + timedelta(i)
        out[d] = middle * level * (closed_level * season[d.month] if d in off else shape(d))
    return out


def backtest(history, first, last, days=28):
    """Forecast four weeks ahead from the first of every month and compare with what happened."""
    actual = {r["date"]: r["offered"] for r in history}
    miss, simple, total, n = 0.0, 0.0, 0.0, 0
    origin = first
    while origin <= last:
        ahead = forecast(history, origin, days)
        for d, v in ahead.items():
            if d not in actual:
                continue
            same = [actual[origin - timedelta((origin - d).days % 7 + 7 * k)] for k in range(4) if origin - timedelta((origin - d).days % 7 + 7 * k) in actual]
            if not same:
                continue
            miss += abs(v - actual[d])
            simple += abs(sum(same) / len(same) - actual[d])
            total += actual[d]
            n += 1
        origin = date(origin.year + origin.month // 12, origin.month % 12 + 1, 1)
    return {"days": n, "error": miss / total, "simple_error": simple / total}


def review():
    history = read()
    years = defaultdict(list)
    for r in history:
        years[r["date"].year].append(r)
    summary = []
    for y, rows in sorted(years.items()):
        offered, gone = sum(r["offered"] for r in rows), sum(r["abandoned"] for r in rows)
        wait = sum(r["wait"] * r["answered"] for r in rows) / sum(r["answered"] for r in rows)
        summary.append({"year": y, "days": len(rows), "offered": offered, "gave_up": gone / offered, "wait": round(wait, 1), "patience": round(wait / (gone / offered))})
    months = defaultdict(lambda: [0, 0, 0])
    for r in history:
        m = months[r["date"].strftime("%Y-%m")]
        m[0] += r["offered"]; m[1] += r["abandoned"]; m[2] += r["wait"] * r["answered"]
    last = history[-1]["date"]
    full = [r for r in history if r["date"].year == 2022]
    ahead = forecast(history, last, 28)
    return {
        "source": {"days": len(history), "first": history[0]["date"].isoformat(), "last": last.isoformat(), "calls": sum(r["offered"] for r in history)},
        "years": summary,
        "months": [[k, v[0], round(v[1] / v[0], 4), round(v[2] / max(1, v[0] - v[1]))] for k, v in sorted(months.items())],
        "patience": round(sum(r["wait"] * r["answered"] for r in full) / sum(r["answered"] for r in full) / (sum(r["abandoned"] for r in full) / sum(r["offered"] for r in full))),
        "weekdays": [round(sum(r["offered"] for r in full if r["date"].weekday() == w) / sum(r["date"].weekday() == w for r in full)) for w in range(7)],
        "forecast": [[d.isoformat(), round(v)] for d, v in ahead.items()],
        "backtest": {"steady": backtest(history, date(2018, 1, 1), date(2019, 12, 1)), "pandemic": backtest(history, date(2020, 3, 1), date(2021, 6, 1)), "recent": backtest(history, date(2021, 7, 1), date(2022, 11, 1))},
    }


def write():
    out = review()
    (ROOT / "web/phone-data.js").write_text("window.PHONES=" + json.dumps(out, separators=(",", ":")) + ";\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in write().items() if k not in ("months", "forecast")}, indent=1))
