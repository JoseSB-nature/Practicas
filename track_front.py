#!/usr/bin/env python3
"""Interactive fluid-front tracker (matplotlib UI).

Workflow
--------
1. CALIBRATION: the first frame is shown. Click the two ends of a known
   distance (e.g. two ruler marks). No key presses needed — after the 2nd
   click the scale is computed and you are taken to navigation.
2. NAVIGATE to the frame where the flow starts:
       a / d  -> previous / next frame
       s / w  -> skip 10 frames forward / back
3. CLICK on the front: that click starts tracking from the current frame.
4. TRACKING: click the front position in every frame; every click is marked
   (red dots + red trajectory) and the video advances one frame. Navigation
   keys still work — go back and click again to correct a frame; 'z' undoes
   the last point.
5. 'q' finishes: front advance and velocity are plotted and the data is
   saved as CSV/PNG next to the video.

Advance is measured along the image x-axis (in cm) relative to the first
clicked front position. The toolbar magnifier can be used to zoom for
precise clicking.

Usage
-----
    python3 track_front.py --ref 24
    python3 track_front.py video.mp4 --ref 24
"""

import argparse
import csv
import glob
import os
import sys

import cv2
import matplotlib.pyplot as plt
import numpy as np

# stop matplotlib toolbar shortcuts from swallowing our keys
# ('s' = save figure, 'a' = toggle all axes, 'w' = y-scale, 'q' = quit, ...)
for _k in ("keymap.save", "keymap.quit", "keymap.quit_all", "keymap.all_axes",
           "keymap.xscale", "keymap.yscale", "keymap.back", "keymap.forward",
           "keymap.home", "keymap.grid", "keymap.fullscreen"):
    try:
        plt.rcParams[_k] = []
    except KeyError:
        pass


def find_video():
    for pat in ("*.mp4", "*.avi", "*.mov", "*.mkv"):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    sys.exit("No video found in the current folder; pass one as argument.")


class Tracker:
    def __init__(self, path, ref_cm):
        self.video = path
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            sys.exit(f"Cannot open video: {path}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.n_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.ref_cm = ref_cm

        self.idx = 0
        self.mode = "calib"        # calib -> nav -> track
        self.calib_pts = []
        self.cm_per_px = None
        self.points = {}           # frame index -> (x, y) clicked front position
        self.last_click = None
        self.done = False

    # ------------------------------------------------------------- frames
    def read_frame(self, idx):
        idx = int(np.clip(idx, 0, self.n_frames - 1))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if not ok:
            sys.exit(f"Failed to read frame {idx}")
        self.idx = idx
        return cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)

    # --------------------------------------------------------------- text
    def title_text(self):
        head = f"frame {self.idx}/{self.n_frames - 1}   t = {self.idx / self.fps:.2f} s"
        if self.cm_per_px is not None:
            head = f"scale: {1 / self.cm_per_px:.2f} px/cm   " + head
        if self.mode == "calib":
            return (f"CALIBRATION: click the two ends of the {self.ref_cm:g} cm "
                    f"reference   ({len(self.calib_pts)}/2 clicks)\n"
                    "after the 2nd click you go straight to navigation")
        if self.mode == "nav":
            return (head + f"   front points: {len(self.points)}\n"
                    "NAVIGATE:  a/d prev-next   s/w skip 10 back/fwd   |   "
                    "CLICK on the front to START tracking   |   q finish")
        return (head + f"   front points: {len(self.points)}\n"
                "TRACKING:  click the front (auto next frame)   |   "
                "z undo   a/d/s/w navigate   q finish & plot")

    # ------------------------------------------------------------ drawing
    def refresh(self):
        if self.calib_pts:
            xs, ys = zip(*self.calib_pts)
            self.calib_dots.set_data(xs, ys)
            if len(self.calib_pts) == 2:
                self.calib_line.set_data(xs, ys)
        if self.points:
            xy = [self.points[f] for f in sorted(self.points)]
            self.pts_line.set_data([p[0] for p in xy], [p[1] for p in xy])
        if self.last_click:
            self.last_mark.set_data([self.last_click[0]], [self.last_click[1]])
        self.ax.set_title(self.title_text(), loc="left", fontsize=9)
        self.fig.canvas.draw_idle()

    def set_frame(self, idx):
        self.img.set_data(self.read_frame(idx))
        self.refresh()

    # -------------------------------------------------------------- events
    def on_click(self, event):
        if event.inaxes is not self.ax or event.xdata is None:
            return
        x, y = int(round(event.xdata)), int(round(event.ydata))
        if self.mode == "calib":
            self.calib_pts.append((x, y))
            if len(self.calib_pts) == 2:
                (x1, y1), (x2, y2) = self.calib_pts
                d_px = float(np.hypot(x2 - x1, y2 - y1))
                if d_px < 1:
                    self.calib_pts.pop()
                    print("The two points are too close, click again.")
                    self.refresh()
                    return
                self.cm_per_px = self.ref_cm / d_px
                self.mode = "nav"
                print(f"Scale set: {d_px:.1f} px = {self.ref_cm:g} cm "
                      f"-> {1 / self.cm_per_px:.2f} px/cm")
            self.refresh()
        else:
            self.points[self.idx] = (x, y)
            self.last_click = (x, y)
            print(f"frame {self.idx}: front at ({x}, {y}) px")
            if self.mode == "nav":
                self.mode = "track"
                print("Tracking started.")
            self.set_frame(self.idx + 1)

    def on_key(self, event):
        if event.key in ("q", "escape"):
            self.done = True
            plt.close(self.fig)
            return
        nav = {"d": 1, "a": -1, "s": 10, "w": -10}.get(event.key)
        if nav is not None:
            self.set_frame(self.idx + nav)
        elif event.key == "z" and self.mode == "track" and self.points:
            last = max(self.points)
            del self.points[last]
            print(f"undo frame {last}")
            self.set_frame(last)

    # --------------------------------------------------------------- data
    def results(self):
        if len(self.points) < 2:
            return None
        frames = np.array(sorted(self.points))
        xy = np.array([self.points[f] for f in frames], dtype=float)
        t = frames / self.fps
        adv = (xy[:, 0] - xy[0, 0]) * self.cm_per_px
        if adv[-1] < 0:            # front advancing towards -x: flip sign
            adv = -adv
        vel = np.gradient(adv, t)
        return t, adv, vel, frames

    def save_and_plot(self):
        res = self.results()
        if res is None:
            print("Fewer than 2 points recorded; nothing to plot.")
            return
        t, adv, vel, frames = res

        stem = os.path.splitext(self.video)[0] + "_front"
        with open(stem + ".csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["frame", "time_s", "advance_cm", "velocity_cm_s"])
            w.writerows(zip(frames, t, adv, vel))

        fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(8, 7))
        ax1.plot(t, adv, ".-")
        ax1.set_ylabel("front advance [cm]")
        ax1.grid(True)
        ax2.plot(t, vel, ".-")
        ax2.set_ylabel("velocity [cm/s]")
        ax2.set_xlabel("time [s]")
        ax2.grid(True)
        fig.suptitle(os.path.basename(self.video))
        fig.tight_layout()
        fig.savefig(stem + ".png", dpi=150)

        print(f"\nSaved: {stem}.csv  and  {stem}.png")
        print(f"Points: {len(t)}   duration: {t[-1] - t[0]:.2f} s   "
              f"total advance: {adv[-1] - adv[0]:.2f} cm   "
              f"mean velocity: {np.mean(np.abs(vel)):.2f} cm/s")
        plt.show()

    # ---------------------------------------------------------------- run
    def run(self):
        frame = self.read_frame(0)
        self.fig, self.ax = plt.subplots(figsize=(12.8, 7.2))
        try:
            self.fig.canvas.manager.set_window_title("Front tracker")
        except Exception:
            pass
        self.img = self.ax.imshow(frame)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.calib_line, = self.ax.plot([], [], "--", color="lime", lw=1.5)
        self.calib_dots, = self.ax.plot([], [], "o", color="lime", ms=8)
        self.pts_line, = self.ax.plot([], [], "o-", color="red", ms=6, lw=1)
        self.last_mark, = self.ax.plot([], [], "x", color="lime", ms=16, mew=2.5)

        self.fig.canvas.mpl_connect("button_press_event", self.on_click)
        self.fig.canvas.mpl_connect("key_press_event", self.on_key)
        self.refresh()

        print("1) Click the two ends of the reference distance on the first frame")
        print("2) a/d = prev/next frame, s/w = skip 10; click the front to start")
        print("3) Click the front each frame; q to finish and plot")
        plt.show(block=False)
        while not self.done and plt.fignum_exists(self.fig.number):
            plt.pause(0.05)

        if plt.fignum_exists(self.fig.number):
            plt.close(self.fig)
        self.save_and_plot()


def main():
    ap = argparse.ArgumentParser(description="Interactive fluid-front tracker")
    ap.add_argument("video", nargs="?", default=None,
                    help="video file (default: first video in current folder)")
    ap.add_argument("--ref", type=float, default=None,
                    help="reference distance in cm, e.g. --ref 24")
    args = ap.parse_args()

    video = args.video or find_video()
    ref = args.ref
    if ref is None:
        ref = float(input("Reference distance in cm (e.g. 24): "))
    print(f"Video: {video}   reference: {ref:g} cm")

    Tracker(video, ref).run()


if __name__ == "__main__":
    main()
