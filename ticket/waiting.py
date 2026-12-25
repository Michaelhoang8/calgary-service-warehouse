"""How long will it take? Asked while plenty of people are still waiting: python -m ticket.waiting

The obvious way averages the ones that are finished. But the slow ones aren't finished yet, so they get left
out, and the answer comes out too short. Kaplan and Meier's way (1958) lets everyone still waiting count for
as long as they've waited so far.
"""

import json
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "ticket"
DAY = np.datetime64("2025-01-01")
END = int((np.datetime64("2026-11-27") - DAY).astype(int))  # when the list was last updated
ASKED = [f"2025-{month:02d}-01" for month in range(3, 13)]
MOST = 0.8  # 8 in 10

# What the City calls it, and what a person would.
SHOWN = {
    "Bylaw - Noise Concerns": "A noisy neighbour",
    "Roads - Signs - Missing - Damaged": "A missing road sign",
    "Roads - Pothole Maintenance": "A pothole",
    "Roads - Streetlight Maintenance": "A streetlight that’s out",
    "Parks - Tree Concern - GIS": "A worrying tree",
    "Corporate - Graffiti Concerns": "Graffiti",
    "Bylaw - Snow and Ice on Sidewalk": "An icy sidewalk",
    "Bylaw - Long Grass - Weeds Infraction": "Long grass and weeds",
    "Bylaw - Material on Public Property": "Stuff left on public land",
    "Roads - Debris on Street/Sidewalk/Boulevard": "Rubbish on the road",
    "Roads - Sidewalk - Curb and Gutter Repair": "A broken sidewalk",
    "Roads - Backlane Maintenance": "A bumpy back lane",
    "Roads - Roadway Maintenance": "A worn-out road",
    "Roads - Traffic or Pedestrian Light Repair": "A broken traffic light",
    "Roads - Dead Animal Pick-Up": "A dead animal",
    "Roads - Signs - Parking": "A parking sign",
    "Roads - Temporary Sign Removal": "A sign that shouldn’t be there",
    "Parks - Garbage - GIS": "A full bin in the park",
    "WATS - Sewer Maintenance": "A sewer problem",
    "WATS - Water Meter Issues": "A water meter problem",
    "WATS - Service and Main Valve Issues": "A stuck water valve",
    "WRS - Cart Management": "A broken bin",
    "WRS - Recycling - Blue Cart": "Missed recycling",
    "CT - Bus Stops": "Something about a bus stop",
    "CT - Bus Route or Bus Schedule": "A bus route or timetable",
    "CT - Lost Property": "Something lost on the bus",
    "Corporate - Encampment Concerns": "A camp in a park",
    "AS - Pick Up Stray": "A stray animal",
    "RSP - Subsidized Programs - Fair Entry": "Applying for a low-income discount",
    "DBBS - RIM - Property Research": "Looking up a property",
    "CFD - Business Licence Inspection - FHB": "A business licence inspection",
    "Bylaw - Disturbance and Behavioural Concerns": "Trouble in a public place",
}


def load():
    """Each request as the day it came in and how many days it took, or -1 if it's still open."""
    files = [
        str(ROOT / page["file"])
        for page in json.loads((ROOT / "data/source-manifest.json").read_text())["pages"]
    ]
    rows = duckdb.execute(
        """
        select service_name, date_diff('day', date '2025-01-01', requested_date::timestamp) as came,
          case when status_description = 'Closed'
            then date_diff('day', requested_date::timestamp, closed_date::timestamp) else -1 end as took
        from read_csv_auto(?, all_varchar = true)
        where status_description in ('Open', 'Closed')
        """,
        [files],
    ).fetchnumpy()
    good = ~np.ma.getmaskarray(rows["took"]) & (
        (np.ma.getdata(rows["took"]) >= 0) | (np.ma.getdata(rows["took"]) == -1)
    )
    names = np.asarray(rows["service_name"])[good]
    came = np.ma.getdata(rows["came"])[good].astype(int)
    took = np.ma.getdata(rows["took"])[good].astype(int)
    out = {}
    for name in np.unique(names):
        mine = names == name
        order = np.lexsort((took[mine], came[mine]))
        out[str(name)] = (came[mine][order], took[mine][order])
    return out


def seen_on(came, took, today):
    """What you'd know that morning, counting up to the end of yesterday."""
    here = came < today
    came, took = came[here], took[here]
    done = (took >= 0) & (came + took < today)
    return np.where(done, took, today - 1 - came), done


def finished_only(waited, done):
    """The obvious way: of the finished ones, what share took this many days or fewer?"""
    counts = np.bincount(waited[done])
    return np.cumsum(counts) / counts.sum()


def everyone(waited, done):
    """Kaplan and Meier: each day, of those who have waited this long, what share gets finished?"""
    left, still = len(waited), 1.0
    ends = np.bincount(waited[done], minlength=waited.max() + 1)
    leaves = np.bincount(waited, minlength=waited.max() + 1)
    share = []
    for day in range(len(leaves)):
        still *= 1 - ends[day] / left if left else 1
        left -= leaves[day]
        share.append(1 - still)
    return np.array(share)


def days_until(share, enough=MOST):
    """The first day that enough of them are done, or None if it never gets there."""
    there = np.flatnonzero(share >= enough - 1e-12)
    return int(there[0]) if len(there) else None


def answers(came, took, today):
    waited, done = seen_on(came, took, today)
    before = came < today
    truth = everyone(*seen_on(came[before], took[before], END))
    return {
        "asked": int(len(waited)),
        "waiting": int((~done).sum()),
        "finished": days_until(finished_only(waited, done)) if done.any() else None,
        "everyone": days_until(everyone(waited, done)),
        "truth": days_until(truth),
    }


def close(guess, truth):
    return guess is not None and abs(guess - truth) <= max(1, truth / 4)


def score(services):
    """Every kind of request, on the first of every month from March, wherever the real answer was over a week."""
    tally = {"tries": 0, "finished": 0, "everyone": 0, "unsure": 0, "short": 0}
    for came, took in services.values():
        for date in ASKED:
            today = int((np.datetime64(date) - DAY).astype(int))
            if (came < today).sum() < 300:
                continue
            a = answers(came, took, today)
            if a["truth"] is None or a["truth"] <= 7 or a["finished"] is None:
                continue
            tally["tries"] += 1
            tally["finished"] += close(a["finished"], a["truth"])
            tally["short"] += a["finished"] < a["truth"]
            tally["everyone"] += close(a["everyone"], a["truth"])
            tally["unsure"] += a["everyone"] is None
    return tally


def main():
    services = load()
    out = {"score": score(services), "services": []}
    for name, shown in SHOWN.items():
        came, took = services[name]
        checks = {}
        for date in ASKED:
            today = int((np.datetime64(date) - DAY).astype(int))
            if (came < today).sum() >= 50:
                checks[date] = answers(came, took, today)
        out["services"].append(
            {
                "name": name,
                "shown": shown,
                "checks": checks,
                "perDay": np.bincount(came, minlength=365).tolist(),
                # One number each: 0 is still open, otherwise the days it took plus one.
                "took": (took + 1).tolist(),
            }
        )
    (HERE / "results.json").write_text(
        json.dumps(
            {
                "score": out["score"],
                "services": [{k: s[k] for k in ("name", "shown", "checks")} for s in out["services"]],
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    packed = bytearray()
    for service in out["services"]:
        for value in service["perDay"] + service["took"]:
            while value > 127:
                packed.append(value & 127 | 128)
                value >>= 7
            packed.append(value)
    (HERE / "tickets.bin").write_bytes(packed)
    print(out["score"], len(packed), "bytes")


if __name__ == "__main__":
    main()
