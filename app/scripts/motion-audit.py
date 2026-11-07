#!/usr/bin/env python3
"""Walk the app on an Android device, record it, and measure how it moves.

    python3 scripts/motion-audit.py <label> [--url exp://100.99.26.117:8081]

For each step it reports frames drawn, dropped-frame share (dumpsys gfxinfo), the
longest gap between frames, and flicker: a screen region that changes and returns
to its old value within 300 ms. That last one finds loading flashes that a frame
counter can't. Results go to /tmp/cutline-audit/<label>/, with a contact sheet of
the most-changed frames per step to look at by eye.

Taps use coordinates read once before recording, because taking a UI snapshot
during a recording disturbs the frames being measured.
"""
import json, os, re, shutil, statistics, subprocess, sys, time

PKG = "host.exp.exponent"
ROOT = "/tmp/cutline-audit"


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw).stdout


def rects():
    """label -> centre of every visible element, from one accessibility snapshot."""
    data = json.loads(sh("agent-device snapshot -i --json") or "{}")
    found = {}

    def walk(n):
        if isinstance(n, dict):
            r, label = n.get("rect"), n.get("label") or n.get("name")
            if isinstance(r, dict) and label and "x" in r:
                found.setdefault(str(label), (r["x"] + r["width"] // 2, r["y"] + r["height"] // 2))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(data)
    return found


def find(words):
    r = rects()
    for k, v in r.items():
        if re.search(words, k):
            return v
    raise SystemExit(f"nothing on screen matches {words!r}: {list(r)[:12]}")


def wait_for(words, tries=40):
    for _ in range(tries):
        if any(re.search(words, k) for k in rects()):
            return
        time.sleep(1)
    raise SystemExit(f"timed out waiting for {words!r}")


def tap(xy):
    sh(f"adb shell input tap {xy[0]} {xy[1]}")


def frames(step, seconds, act, out):
    """Reset gfxinfo, record while `act` runs, and return one row of measurements."""
    sh(f"adb shell dumpsys gfxinfo {PKG} reset")
    rec = subprocess.Popen(f"adb shell screenrecord --bit-rate 10000000 --time-limit {seconds} /sdcard/a.mp4", shell=True)
    time.sleep(0.8)
    act()
    rec.wait()
    gfx = sh(f"adb shell dumpsys gfxinfo {PKG}")
    video = f"{out}/{step}.mp4"
    sh(f"adb pull /sdcard/a.mp4 {video}")
    total = re.search(r"Total frames rendered: (\d+)", gfx)
    janky = re.search(r"Janky frames: (\d+)", gfx)
    p95 = re.search(r"95th percentile: (\d+)ms", gfx)
    row = {"step": step, "frames": int(total[1]) if total else 0, "janky": int(janky[1]) if janky else 0,
           "p95_ms": int(p95[1]) if p95 else None}
    row["janky_pct"] = round(100 * row["janky"] / row["frames"]) if row["frames"] else 0
    row.update(video_stats(video, out, step))
    return row


def video_stats(video, out, step):
    times = [float(t) for t in sh(f"ffprobe -v error -select_streams v -show_entries packet=pts_time -of csv=p=0 {video}").replace(",", " ").split()]
    d = f"{out}/{step}-frames"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", "scale=18:40", "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "image2", f"{d}/%05d.pgm"], stderr=subprocess.DEVNULL)
    grids = []
    for f in sorted(os.listdir(d)):
        grids.append(open(f"{d}/{f}", "rb").read()[-18 * 40:])
    flicker, moves = [], []
    n = min(len(grids), len(times))
    for i in range(1, n):
        moved = sum(abs(a - b) for a, b in zip(grids[i], grids[i - 1])) / len(grids[i])
        moves.append((round(moved, 1), i))
    # A flash: tiles jump away from a frame and come back to it soon after.
    i = 0
    while i < n - 1:
        for j in range(i + 2, n):
            if times[j] - times[i] > 0.30:
                break
            mid = [sum(1 for a, b in zip(grids[k], grids[i]) if abs(a - b) > 40) for k in range(i + 1, j)]
            back = sum(1 for a, b in zip(grids[j], grids[i]) if abs(a - b) > 40)
            if max(mid) >= 40 and back <= 6:
                flicker.append(round(times[i] - times[0], 2))
                i = j
                break
        i += 1
    picks = sorted(sorted(moves, reverse=True)[:6], key=lambda m: m[1])
    if picks:
        full = f"{d}/full"
        os.makedirs(full)
        subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", "scale=170:-1", "-fps_mode", "passthrough", "-f", "image2", f"{full}/%05d.png"], stderr=subprocess.DEVNULL)
        shots = [f"{full}/{p[1] + 1:05d}.png" for p in picks]
        subprocess.run(["magick", *[s for s in shots if os.path.exists(s)], "+append", f"{out}/{step}.png"], stderr=subprocess.DEVNULL)
        shutil.rmtree(full)
    shutil.rmtree(d, ignore_errors=True)
    # screenrecord only writes frames that changed, so a gap only counts as a stall
    # when the screen was moving on both sides of it.
    moving = {i for m, i in moves if m > 0.4}
    gaps = [round((times[i] - times[i - 1]) * 1000) for i in moving if i - 1 in moving]
    return {"video_frames": len(times), "worst_gap_ms": max(gaps, default=0), "flicker_at": flicker}


def main():
    label = sys.argv[1]
    url = sys.argv[sys.argv.index("--url") + 1] if "--url" in sys.argv else "exp://100.99.26.117:8081"
    out = f"{ROOT}/{label}"
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    rows = []

    def show():
        rows.append(row)
        print(f"{row['step']:<14} drawn {row['video_frames']:>4}  gfx {row['frames']:>4}  janky {row['janky_pct']:>3}%  p95 {row['p95_ms']}ms  worst gap {row['worst_gap_ms']}ms  flicker {row['flicker_at']}", flush=True)

    def launch():
        sh(f'adb shell am start -a android.intent.action.VIEW -d "{url}" {PKG}')

    sh(f"adb shell am force-stop {PKG}")
    time.sleep(1)
    row = frames("cold-open", 12, launch, out); show()
    wait_for("Where to")
    later, recent = find("^Later|, Later"), find("Kew Gardens")
    # Reopening Home repeats its data load, which is where a flash would show.
    row = frames("sheet-open", 5, lambda: tap(later), out); show()
    wait_for("Time of day")
    scrub = find("Time of day")
    day = find("Sat ")

    def drag():
        y = scrub[1]
        sh(f"adb shell input swipe 200 {y} 880 {y} 1500")

    row = frames("slider-drag", 5, drag, out); show()
    row = frames("day-change", 4, lambda: tap(day), out); show()
    sh("adb shell input keyevent 4")
    time.sleep(1)
    row = frames("results-load", 10, lambda: tap(recent), out); show()
    wait_for("See the route", 30)
    time.sleep(6)
    rows_now = [(k, v) for k, v in rects().items() if re.search(r"minutes riding, \d+ minutes total, arrive", k)]
    if len(rows_now) > 1:
        row = frames("row-to-plate", 4, lambda: tap(rows_now[1][1]), out); show()
    fastest = find("^Fastest")
    row = frames("preference", 7, lambda: tap(fastest), out); show()
    time.sleep(2)
    tap(find("^Least riding"))
    time.sleep(5)
    button = find("See the route")
    row = frames("open-route", 5, lambda: tap(button), out); show()
    row = frames("back", 4, lambda: sh("adb shell input keyevent 4"), out); show()
    row = frames("home-return", 4, lambda: sh("adb shell input keyevent 4"), out); show()
    tap(find("Where to"))
    time.sleep(1.5)

    def typing():
        for word in ("Lon", "don", "%sBri", "dge"):
            sh(f"adb shell input text {word}")
            time.sleep(0.5)

    row = frames("search-typing", 6, typing, out); show()
    sh("adb shell input keyevent 4")
    time.sleep(0.5)
    sh("adb shell input keyevent 4")
    json.dump(rows, open(f"{out}/audit.json", "w"), indent=1)
    print(f"total janky {round(statistics.mean(r['janky_pct'] for r in rows))}% mean, flicker events {sum(len(r['flicker_at']) for r in rows)}, worst gap {max(r['worst_gap_ms'] for r in rows)}ms")
    print(out)


if __name__ == "__main__":
    main()
