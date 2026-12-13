"""Folio lamp logger.

Reads the lamp's status over USB serial, saves every reading to a CSV file,
and draws a graph of the session when you stop (Ctrl+C).

The lamp sends one line per change, in the same format the Folio web app reads:
    S1,62           on, brightness 62 %
    S0,0            off
    {"on": true, "brightness": 62}   (JSON also works)
    120,62          lux, brightness (plain numbers also work)

Setup (once):
    pip install pyserial matplotlib

Run (close the Folio page's lamp connection first: only one program can use the port):
    python3 tools/lamp_log.py                 # finds the Arduino port by itself
    python3 tools/lamp_log.py --port /dev/cu.usbmodem1101
    python3 tools/lamp_log.py --minutes 30    # stop by itself after 30 minutes

Output, in tools/logs/:
    lamp-YYYYMMDD-HHMMSS.csv   time, seconds, on, brightness
    lamp-YYYYMMDD-HHMMSS.png   brightness over time, light-on time shaded
"""

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from serial.tools import list_ports

BAUD = 9600  # the same speed as the Arduino sketch and the web app
STATUS = re.compile(r"^S([01]),(\d{1,3})$")


def parse_line(line):
    """One serial line -> (on, brightness), or None if it is not a reading."""
    value = line.strip()
    if not value:
        return None
    m = STATUS.match(value)
    if m:
        return m.group(1) == "1", int(m.group(2))
    try:
        record = json.loads(value)
        brightness = record.get("brightness")
        on = record.get("on")
        if not isinstance(on, bool):
            on = (record.get("lux") or 0) > 0
        return on, None if brightness is None else int(brightness)
    except (ValueError, AttributeError):
        pass
    parts = [p.strip() for p in value.split(",")]
    try:
        numbers = [float(p) for p in parts]
    except ValueError:
        return None
    on = numbers[0] > 0
    brightness = int(numbers[1]) if len(numbers) > 1 else None
    return on, brightness


def find_port():
    """The first port that looks like an Arduino (usbmodem / usbserial / wchusbserial)."""
    for port in list_ports.comports():
        name = f"{port.device} {port.description}".lower()
        if any(key in name for key in ("usbmodem", "usbserial", "arduino", "wchusb", "ttyacm", "ttyusb")):
            return port.device
    return None


def summary(rows):
    """Light-on time and average brightness while on."""
    on_seconds = 0.0
    weighted = 0.0
    for a, b in zip(rows, rows[1:]):
        if a["on"]:
            span = b["seconds"] - a["seconds"]
            on_seconds += span
            weighted += span * (a["brightness"] or 0)
    average = weighted / on_seconds if on_seconds else 0
    return on_seconds, average


def draw(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = [r["seconds"] / 60 for r in rows]
    level = [(r["brightness"] or 0) if r["on"] else 0 for r in rows]
    fig, ax = plt.subplots(figsize=(8, 3), dpi=150)
    ax.step(t, level, where="post", color="#161616", linewidth=2)
    ax.fill_between(t, level, step="post", color="#a6a6a6", alpha=0.5)
    ax.set_xlabel("Minutes")
    ax.set_ylabel("Brightness (%)")
    ax.set_ylim(0, 100)
    ax.set_xlim(0, max(t[-1], 1))
    on_seconds, average = summary(rows)
    ax.set_title(f"Light on {on_seconds / 60:.1f} min, average {average:.0f}% while on", loc="left", fontsize=10)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Log the Folio lamp to CSV and draw a graph.")
    parser.add_argument("--port", help="serial port, e.g. /dev/cu.usbmodem1101 (found automatically if left out)")
    parser.add_argument("--minutes", type=float, help="stop after this many minutes (default: until Ctrl+C)")
    args = parser.parse_args()

    port = args.port or find_port()
    if not port:
        sys.exit("No Arduino port found. Plug in the lamp, or pass --port. Ports: "
                 + ", ".join(p.device for p in list_ports.comports()))

    out_dir = Path(__file__).resolve().parent / "logs"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    csv_path = out_dir / f"lamp-{stamp}.csv"
    png_path = out_dir / f"lamp-{stamp}.png"

    rows = []
    start = time.monotonic()
    print(f"Listening on {port} at {BAUD} baud. Press Ctrl+C to stop.")
    with serial.Serial(port, BAUD, timeout=1) as link, open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "seconds", "on", "brightness"])
        try:
            while args.minutes is None or time.monotonic() - start < args.minutes * 60:
                raw = link.readline().decode("utf-8", errors="ignore")
                reading = parse_line(raw)
                if reading is None:
                    continue
                on, brightness = reading
                if brightness is None and rows:
                    brightness = rows[-1]["brightness"]  # a line without brightness keeps the last value
                row = {"time": datetime.now().isoformat(timespec="seconds"),
                       "seconds": round(time.monotonic() - start, 2), "on": on, "brightness": brightness}
                rows.append(row)
                writer.writerow([row["time"], row["seconds"], int(on), "" if brightness is None else brightness])
                f.flush()
                print(f"{row['time']}  {'ON ' if on else 'OFF'}  {brightness if brightness is not None else '-'}%")
        except KeyboardInterrupt:
            pass

    if not rows:
        print("No readings came in. Is the Folio page still connected to the lamp?")
        return
    # close the last stretch at the moment of stopping
    rows.append({**rows[-1], "seconds": round(time.monotonic() - start, 2)})
    on_seconds, average = summary(rows)
    draw(rows, png_path)
    print(f"\nLight on for {on_seconds / 60:.1f} min, average brightness {average:.0f}% while on.")
    print(f"Saved {csv_path}")
    print(f"Saved {png_path}")


if __name__ == "__main__":
    main()
