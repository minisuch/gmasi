"""Folio reading report.

Reads the reading sessions the Folio web app saved in Supabase and draws one
picture with two charts:
    1. Minutes read per book
    2. Minutes read at each brightness (from the light the lamp recorded every 30 s)

Nothing to plug in: it only reads the records that are already saved.

Setup (once):
    pip install matplotlib

Run (in the gmasi folder):
    python3 tools/reading_report.py

Output, in tools/logs/:
    reading-report-YYYYMMDD.png   the two charts
    reading-report-YYYYMMDD.csv   one row per session: title, start, minutes, average brightness
"""

import csv
import json
import ssl
import subprocess
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# The same project and publishable key as index.html. The publishable key is safe to share;
# never put a secret or service_role key here.
SUPABASE_URL = "https://vbtykomgxyhkyqlizukf.supabase.co"
SUPABASE_KEY = "sb_publishable_pkhYmyMeofWz78EgX1koXQ_XLEJGBgp"

# Folio colors
PAPER, INK, INK_60, INK_30, INK_10 = "#ebebeb", "#161616", "#5a5a5a", "#a6a6a6", "#d3d3d3"

BANDS = [("Off", 0, 0), ("1–25%", 1, 25), ("26–50%", 26, 50), ("51–75%", 51, 75), ("76–100%", 76, 100)]


def fetch_sessions():
    url = f"{SUPABASE_URL}/rest/v1/reading_sessions?select=*&order=started_at.asc"
    request = urllib.request.Request(url, headers={"apikey": SUPABASE_KEY})
    try:
        import certifi  # Python from python.org on a Mac often lacks the web certificates

        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = None
    try:
        with urllib.request.urlopen(request, timeout=20, context=context) as response:
            return json.load(response)
    except urllib.error.URLError:
        # fall back to the Mac's own curl, which uses the system certificates
        out = subprocess.run(["curl", "-sf", url, "-H", f"apikey: {SUPABASE_KEY}"],
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)


def light_values(session):
    light = session.get("light") or {}
    values = light.get("v") if isinstance(light, dict) else None
    return [max(0, min(100, int(v))) for v in values] if values else []


def summarize(sessions):
    by_book = defaultdict(float)  # minutes
    by_band = defaultdict(float)  # minutes
    for s in sessions:
        minutes = s["seconds"] / 60
        by_book[s["title"]] += minutes
        values = light_values(s)
        if not values:
            continue
        share = minutes / len(values)  # each sample stands for an equal slice of the session
        for v in values:
            for name, low, high in BANDS:
                if low <= v <= high:
                    by_band[name] += share
                    break
    return by_book, by_band


def fmt(minutes):
    return f"{minutes:.0f} min" if minutes >= 10 else f"{minutes:.1f} min"


def bar_chart(ax, labels, values, title):
    ax.set_facecolor(PAPER)
    y = range(len(labels))
    ax.barh(y, values, height=0.6, color=INK)
    ax.set_yticks(list(y), labels, color=INK, fontsize=10)
    ax.invert_yaxis()  # first item on top
    ax.set_title(title, loc="left", color=INK, fontsize=12, pad=10)
    top = max(values) if values and max(values) > 0 else 1
    ax.set_xlim(0, top * 1.25)
    for i, v in enumerate(values):
        ax.text(v + top * 0.02, i, fmt(v), va="center", color=INK_60, fontsize=9)
    ax.tick_params(axis="x", colors=INK_60, labelsize=8)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=INK_10, linewidth=1)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(INK_30)


def main():
    sessions = fetch_sessions()
    if not sessions:
        print("No reading sessions in Supabase yet. Read with the lamp first, then run this again.")
        return

    by_book, by_band = summarize(sessions)
    books = sorted(by_book, key=by_book.get, reverse=True)
    total = sum(by_book.values())
    first = sessions[0]["started_at"][:10]
    last = sessions[-1]["started_at"][:10]

    out_dir = Path(__file__).resolve().parent / "logs"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d")
    png_path = out_dir / f"reading-report-{stamp}.png"
    csv_path = out_dir / f"reading-report-{stamp}.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "started_at", "minutes", "average_brightness"])
        for s in sessions:
            values = light_values(s)
            average = round(sum(values) / len(values)) if values else ""
            writer.writerow([s["title"], s["started_at"], round(s["seconds"] / 60, 2), average])

    # the two charts side by side, so the image is wide rather than tall
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12, 1.8 + 0.42 * max(len(books), len(BANDS))),
        facecolor=PAPER,
    )
    bar_chart(ax1, books, [by_book[b] for b in books], "Minutes read per book")
    bar_chart(ax2, [b[0] for b in BANDS], [by_band.get(b[0], 0) for b in BANDS], "Minutes read at each brightness")
    fig.suptitle(
        f"Folio reading, {first} to {last}: {len(sessions)} sessions, {fmt(total)}",
        x=0.02, y=0.98, ha="left", color=INK, fontsize=13,
    )
    fig.text(0.02, 0.01, "Source: Folio records in Supabase (reading_sessions)", color=INK_60, fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 0.96), w_pad=3)
    fig.savefig(png_path, dpi=200, facecolor=PAPER)

    print(f"{len(sessions)} sessions, {len(books)} books, {fmt(total)} in all ({first} to {last})")
    for b in books:
        print(f"  {b}: {fmt(by_book[b])}")
    print(f"Saved {png_path}")
    print(f"Saved {csv_path}")


if __name__ == "__main__":
    main()
