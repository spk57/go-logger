#!/usr/bin/env python3
"""Plot measures from logger.csv over time.

Examples:
  uv run plot_logger.py --name temperature --location Office
  uv run plot_logger.py -n humidity -l pumproom --start-date 2026-12-01 --start-time 08:00
  uv run plot_logger.py -n temperature -n humidity --start-date 2026-12-07 -o out.png
  uv run plot_logger.py -n temperature -l Office --start-date 2026-12-07 --report

Run with uv (installs matplotlib automatically): uv run plot_logger.py ...
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone

import matplotlib

import matplotlib.pyplot as plt


def parse_args():
    p = argparse.ArgumentParser(description="Plot logger.csv measures over time")
    p.add_argument("-f", "--file", default="logger.csv", help="CSV file (default: logger.csv)")
    p.add_argument("-n", "--name", action="append",
                   help="measure name, e.g. temperature (repeatable; default: all numeric)")
    p.add_argument("-l", "--location", help="location (case-insensitive; default: all)")
    p.add_argument("-d", "--start-date", help="start date, YYYY-MM-DD (UTC; default: beginning)")
    p.add_argument("-t", "--start-time", default="00:00",
                   help="start time, HH:MM[:SS] (UTC; default 00:00; used with --start-date, "
                        "or today if only a time is given)")
    p.add_argument("-o", "--output", help="save to image file instead of showing a window")
    p.add_argument("-r", "--report", action="store_true",
                   help="print daily high/low/mean per measure and location (UTC days); "
                        "no plot unless --output is also given")
    return p.parse_args()


def print_report(series):
    for (name, loc), (xs, ys) in sorted(series.items()):
        days = defaultdict(list)
        for ts, val in zip(xs, ys):
            days[ts.astimezone(timezone.utc).date()].append(val)
        print(f"\n{name} - {loc}")
        print(f"  {'Date (UTC)':<10}  {'Count':>6}  {'Low':>8}  {'High':>8}  {'Mean':>8}")
        for day, vals in sorted(days.items()):
            print(f"  {day.isoformat():<10}  {len(vals):>6}  {min(vals):>8.2f}  "
                  f"{max(vals):>8.2f}  {sum(vals) / len(vals):>8.2f}")


def parse_start(date_s, time_s):
    if not date_s and time_s == "00:00":
        return None
    if date_s:
        day = datetime.strptime(date_s, "%Y-%m-%d").date()
    else:
        day = datetime.now(timezone.utc).date()
    fmt = "%H:%M:%S" if time_s.count(":") == 2 else "%H:%M"
    t = datetime.strptime(time_s, fmt).time()
    return datetime.combine(day, t, tzinfo=timezone.utc)


def main():
    args = parse_args()
    if args.output:
        matplotlib.use("Agg")

    try:
        start = parse_start(args.start_date, args.start_time)
    except ValueError as e:
        sys.exit(f"Bad start date/time: {e}")

    names = {n.lower() for n in args.name} if args.name else None
    loc = args.location.lower() if args.location else None

    series = defaultdict(lambda: ([], []))  # (name, location) -> (times, values)
    with open(args.file, newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("transaction", "") not in ("", "logging"):  # blank = older clients that omit it
                continue
            name = row.get("name", "")
            if names and name.lower() not in names:
                continue
            row_loc = row.get("location", "")
            if loc and row_loc.lower() != loc:
                continue
            try:
                ts = datetime.fromisoformat(row["datetime"].replace("Z", "+00:00"))
                val = float(row["value"])
            except (ValueError, KeyError):
                continue
            if start and ts < start:
                continue
            xs, ys = series[(name, row_loc.lower() or "(none)")]
            xs.append(ts)
            ys.append(val)

    if not series:
        sys.exit("No matching data.")

    if args.report:
        print_report(series)
        if not args.output:
            return

    # One subplot per measure name so differing units don't share an axis.
    by_name = defaultdict(list)
    for (name, l), data in series.items():
        by_name[name].append((l, data))

    fig, axes = plt.subplots(len(by_name), 1, sharex=True,
                             figsize=(11, 3.2 * len(by_name)), squeeze=False)
    for ax, (name, entries) in zip(axes[:, 0], sorted(by_name.items())):
        for l, (xs, ys) in sorted(entries):
            ax.plot(xs, ys, linewidth=1, label=l)
        ax.set_ylabel(name)
        ax.grid(True, alpha=0.3)
        if len(entries) > 1 or loc is None:
            ax.legend(title="location", loc="upper left", fontsize="small")
    title = args.file
    if loc:
        title += f" - {args.location}"
    if start:
        title += f" (since {start:%Y-%m-%d %H:%M} UTC)"
    fig.suptitle(title)
    axes[-1, 0].set_xlabel("time (UTC)")
    fig.autofmt_xdate()
    fig.tight_layout()

    if args.output:
        fig.savefig(args.output, dpi=120)
        print(f"Saved {args.output}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
