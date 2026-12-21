"""Draw every figure into graphs/ as PNG and PDF (python -m stride.plots).

Monochrome: groups are told apart by line style, marker and grey level, never by colour.

python -m stride.plots --svg-neutral writes language-neutral SVGs to graphs/svg/ instead, with every
text keyed for translation and the chronophotography caption left out (see stride/svg_neutral.py);
the PNG and PDF are left alone.
"""

from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

from . import config as C
from .analyse import demo_cycle_trial, load_group
from .kinematics import BONES

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": "0.9",
        "grid.linewidth": 0.6,
        "legend.frameon": False,
        "savefig.bbox": "tight",
        "figure.dpi": 110,
        "svg.hashsalt": "stride",
    }
)

STYLE = {
    "S09": dict(color="0.0", ls="-", lw=1.6, marker="o"),
    "S35": dict(color="0.45", ls="--", lw=1.6, marker="s"),
    "S16j": dict(color="0.6", ls=":", lw=1.5, marker="^"),
    "S16r": dict(color="0.25", ls="-.", lw=1.5, marker="v"),
}
JOINT_LABEL = {"hip": "Hip flexion (+) / extension (−)", "knee": "Knee flexion", "ankle": "Ankle dorsiflexion (+) / plantarflexion (−)"}


SVG = None  # an svg_neutral.Exporter in --svg-neutral mode

# --svg-neutral: the site image each figure replaces, and its size in bytes (the SVG's gzip budget)
SITE = {g: (f"src/assets/docs/stride/{g.replace('_', '-')}.webp", b) for g, b in (
    ("chronophotography", 53016), ("gait_diagram", 37470), ("joint_angles", 73278), ("sensitivity", 56872),
    ("speed_relations", 37596), ("variability", 42218), ("vertical_oscillation", 42182))}


def save(fig, name):
    if SVG is not None:
        SVG.save(fig, name)
        return
    C.GRAPHS_DIR.mkdir(exist_ok=True)
    fig.savefig(C.GRAPHS_DIR / f"{name}.png", dpi=200)
    fig.savefig(C.GRAPHS_DIR / f"{name}.pdf", metadata={"CreationDate": None})  # reproducible bytes
    plt.close(fig)


def line_kw(key):
    s = dict(STYLE[key])
    s.pop("marker")
    return s


def joint_angles(metrics, curves):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    pct = np.arange(C.CYCLE_POINTS)
    for ax, j in zip(axes, ("hip", "knee", "ankle")):
        for key in C.GROUPS:
            mu, sd = curves[f"{key}_{j}_mean"], curves[f"{key}_{j}_sd"]
            n = len(curves[f"{key}_{j}_all"])
            ax.plot(pct, mu, label=f"{metrics['groups'][key]['label']} (n = {n})", **line_kw(key))
            if key in ("S09", "S35"):
                ax.fill_between(pct, mu - sd, mu + sd, color=STYLE[key]["color"], alpha=0.12, lw=0)
            to = np.nanmean(curves[f"{key}_toe_off_pct"])
            ax.axvline(to, color=STYLE[key]["color"], ls=STYLE[key]["ls"], lw=0.7, alpha=0.6)
        ax.set_title(JOINT_LABEL[j], fontsize=9.5)
        ax.set_xlabel("gait cycle (%), foot strike to foot strike")
        ax.set_xlim(0, 100)
        ax.axhline(0, color="0.6", lw=0.5)
    axes[0].set_ylabel("angle (deg)")
    axes[1].text(14, 4, "stance", fontsize=8, color="0.3")
    axes[1].text(55, 4, "swing", fontsize=8, color="0.3")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=8.5, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "joint_angles")


def gait_diagram():
    """Contact timeline for every trial of the two main groups (black = left, grey = right)."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharex=True)
    for ax, key in zip(axes, ("S09", "S35")):
        trials = load_group(key)
        for i, (tr, *_rest) in enumerate(trials):
            sag, contacts = _rest[2], _rest[3]
            y = len(trials) - 1 - i
            T = sag.t[-1]
            ax.plot([0, T], [y, y], color="0.85", lw=0.6)
            for k in contacts:
                a = 0 if np.isnan(k.t_on) else k.t_on
                b = T if np.isnan(k.t_off) else k.t_off
                yy = y + (0.17 if k.side == "l" else -0.17)
                ax.plot([a, b], [yy, yy], color="0.0" if k.side == "l" else "0.55", lw=5.5, solid_capstyle="butt")
                if np.isfinite(k.t_on):
                    ax.plot([k.t_on], [yy], marker="|", color="0.0", ms=9, mew=1.2)
        ax.set_yticks(range(len(trials)), [f"{C.GROUPS[key]['subject']}_{t[0]}" for t in trials][::-1], fontsize=8)
        ax.set_title(C.GROUPS[key]["label"], fontsize=10)
        ax.set_xlabel("time (s)")
        ax.grid(axis="y", visible=False)
    axes[0].plot([], [], color="0.0", lw=5.5, label="left foot on the ground")
    axes[0].plot([], [], color="0.55", lw=5.5, label="right foot on the ground")
    axes[0].plot([], [], marker="|", color="0.0", ms=9, ls="none", label="foot strike")
    fig.legend(loc="lower center", ncol=3, fontsize=8.5, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "gait_diagram")


def vertical_oscillation(metrics, curves):
    key, skel, motion, sag, contacts, tm = demo_cycle_trial()
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.4), gridspec_kw={"width_ratios": [2.2, 1]})
    y = sag.xy["pelvis"][:, 1] * 100
    a.plot(sag.t, y, color="0.0", lw=1.6)
    lo = y.max() + 0.8  # contact labels above the curve
    a.set_ylim(y.min() - 1, y.max() + 2.2)
    for k in contacts:
        t0 = 0 if np.isnan(k.t_on) else k.t_on
        t1 = sag.t[-1] if np.isnan(k.t_off) else k.t_off
        a.axvspan(t0, t1, color="0.0" if k.side == "l" else "0.5", alpha=0.10, lw=0)
        a.text((t0 + t1) / 2, lo, "L" if k.side == "l" else "R", ha="center", fontsize=8, color="0.3")
    a.set_xlabel("time (s)")
    a.set_ylabel("pelvis height (cm)")
    a.set_title(f"Trial {metrics['demo_trial']}: pelvis height, shaded while a foot is on the ground", fontsize=9.5)
    keys = list(C.GROUPS)
    for i, k in enumerate(keys):
        v = curves[f"{k}_vo"] * 100
        x = i + np.linspace(-0.15, 0.15, len(v))
        b.plot(x, v, ls="none", marker=STYLE[k]["marker"], ms=4, mfc="white", mec=STYLE[k]["color"])
        b.errorbar(i + 0.32, v.mean(), yerr=v.std(ddof=1), fmt="_", color="0.0", ms=10, capsize=3, lw=1)
    ref = 7.7
    b.axhspan(ref - 1.2, ref + 1.2, color="0.0", alpha=0.07, lw=0)
    b.set_title("band: recreational runners, centre of mass\n(Malisoux et al. 2023, mean ± 1 SD)", fontsize=8, color="0.3")
    b.set_xticks(range(len(keys)), [metrics["groups"][k]["label"].replace("Subject ", "S").replace(", ", "\n") for k in keys], fontsize=8)
    b.set_ylabel("vertical oscillation per step (cm)")
    b.set_xlim(-0.5, len(keys) - 0.3)
    fig.tight_layout()
    save(fig, "vertical_oscillation")


def _segments(xy, frame, dx=0.0):
    return [[(xy[a][frame, 0] + dx, xy[a][frame, 1]), (xy[b][frame, 0] + dx, xy[b][frame, 1])] for a, b in BONES]


def chronophotography():
    """Stroboscopic strip of the demo trial: one pose every 100 ms, older poses fainter (Marey style)."""
    key, skel, motion, sag, contacts, tm = demo_cycle_trial()
    xy = sag.xy
    frames = np.arange(sag.n - 1, -1, -12)[::-1]  # end on the last frame
    # the viewer looks along -(forward x up): the side whose hip is on +lateral faces the viewer
    far_side = "r" if np.mean(sag.lateral["lhip"] - sag.lateral["rhip"]) > 0 else "l"
    xs = np.concatenate([xy[j][frames, 0] for j in ("lball", "rball", "lknee", "rknee", "head", "lwrist", "rwrist")])
    xlim, ylim = (xs.min() - 0.15, xs.max() + 0.15), (-0.25, 1.85)
    h = 2.9
    fig = plt.figure(figsize=(h * (xlim[1] - xlim[0]) / (ylim[1] - ylim[0]), h), facecolor="black")
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_facecolor("black")
    for i, f in enumerate(frames):
        age = (len(frames) - 1 - i) / max(len(frames) - 1, 1)
        alpha = 0.22 + 0.78 * (1 - age) ** 1.5
        segs = _segments(xy, f)
        far = [a.startswith(far_side) or b.startswith(far_side) for a, b in BONES]
        cols = [(1, 1, 1, alpha * (0.45 if fa else 1.0)) for fa in far]
        ax.add_collection(LineCollection(segs, colors=cols, linewidths=1.2, capstyle="round"))
        hx, hy = xy["head"][f]
        ax.plot(hx, hy + 0.07, "o", ms=4, mfc=(1, 1, 1, alpha), mec="none")
    for k in contacts:
        if np.isfinite(k.t_on):
            ax.plot([k.x - 0.07, k.x + 0.07], [-0.03, -0.03], color="white", lw=2.4, solid_capstyle="butt")
    ax.axhline(-0.045, color="0.45", lw=0.5)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    ax.text(xlim[0] + 0.05, -0.2, f"CMU trial {'_'.join(C.DEMO_TRIAL)}, one pose every 100 ms; ticks on the ground line mark foot strikes; "
             "far-side limbs dimmer", color="0.7", fontsize=8, va="bottom", gid="caption")  # not in the SVG export
    ax.set_aspect("equal")
    save(fig, "chronophotography")


def variability(metrics, curves):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.3))
    keys = list(C.GROUPS)
    for ax, (q, lab, scale) in zip(axes, (("stride_time", "stride time (ms)", 1000), ("stride_length", "stride length (m)", 1),
                                          ("contact_time", "ground contact time (ms)", 1000))):
        for i, k in enumerate(keys):
            v = curves[f"{k}_{q}"] * scale
            x = i + np.linspace(-0.18, 0.18, len(v)) if len(v) > 1 else np.array([float(i)])
            ax.plot(x, v, ls="none", marker=STYLE[k]["marker"], ms=4, mfc="white", mec=STYLE[k]["color"])
            ax.errorbar(i + 0.34, v.mean(), yerr=v.std(ddof=1) if len(v) > 1 else 0, fmt="_", color="0.0", ms=10, capsize=3, lw=1)
            cv = 100 * v.std(ddof=1) / v.mean() if len(v) > 1 else 0
            ax.annotate(f"CV {cv:.1f}%", (i, 1), xycoords=("data", "axes fraction"), xytext=(0, 4), textcoords="offset points",
                        ha="center", fontsize=7, color="0.35")
        ax.set_xticks(range(len(keys)), [metrics["groups"][k]["label"].replace("Subject ", "S").replace(", ", "\n") for k in keys], fontsize=7.5)
        ax.set_ylabel(lab)
        ax.set_xlim(-0.5, len(keys) - 0.4)
    fig.tight_layout()
    save(fig, "variability")


def speed_relations(metrics):
    """Cadence and step length against speed, trial by trial, with the population trend."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.4))
    for row in metrics["trials"]:
        st = STYLE[row["group"]]
        if row["cadence_spm"] is None:
            continue
        a.plot(row["speed_m_s"], row["cadence_spm"], ls="none", marker=st["marker"], ms=5, mfc="white", mec=st["color"])
        b.plot(row["speed_m_s"], row["step_length_m"], ls="none", marker=st["marker"], ms=5, mfc="white", mec=st["color"])
    v = np.linspace(2.5, 4.3, 10)
    kmh = v * 3.6
    a.plot(v, 164 + 3.07 * (kmh - 9.9), color="0.6", lw=1, ls="--")
    a.fill_between(v, 155 + 3.07 * (kmh - 9.9), 173 + 3.07 * (kmh - 9.9), color="0.0", alpha=0.06, lw=0)
    b.plot(v, 1.00 + 0.083 * (kmh - 9.9), color="0.6", lw=1, ls="--")
    b.fill_between(v, 0.86 + 0.083 * (kmh - 9.9), 1.14 + 0.083 * (kmh - 9.9), color="0.0", alpha=0.06, lw=0)
    a.set_xlabel("speed (m/s)")
    a.set_ylabel("cadence (steps/min)")
    b.set_xlabel("speed (m/s)")
    b.set_ylabel("step length (m)")
    for k in C.GROUPS:
        a.plot([], [], ls="none", marker=STYLE[k]["marker"], mfc="white", mec=STYLE[k]["color"], label=metrics["groups"][k]["label"])
    a.plot([], [], color="0.6", ls="--", label="recreational runners, mean ± 1 SD\n(Malisoux et al. 2023)")
    fig.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=8)
    fig.tight_layout()
    save(fig, "speed_relations")


def sensitivity(metrics):
    sens = metrics["sensitivity_contact_speed"]
    thr = np.array([float(t) for t in sens])
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(11, 3.2))
    for k in C.GROUPS:
        kw = line_kw(k)
        a.plot(thr, [sens[t][k]["contact_time_s"] * 1000 for t in sens], marker=STYLE[k]["marker"], ms=4, mfc="white", **kw, label=metrics["groups"][k]["label"])
        b.plot(thr, [sens[t][k]["duty_factor"] * 100 for t in sens], marker=STYLE[k]["marker"], ms=4, mfc="white", **kw)
        c.plot(thr, [sens[t][k]["cadence_spm"] for t in sens], marker=STYLE[k]["marker"], ms=4, mfc="white", **kw)
    for ax, lab in ((a, "mean contact time (ms)"), (b, "duty factor (%)"), (c, "cadence (steps/min)")):
        ax.axvline(C.CONTACT_SPEED, color="0.7", lw=0.8)
        ax.set_xlabel("contact-speed threshold (m/s)")
        ax.set_ylabel(lab)
    c.set_ylim(140, 180)
    fig.legend(*a.get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=8.5, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "sensitivity")


def main():
    metrics = json.loads((C.RESULTS_DIR / "metrics.json").read_text())
    curves = dict(np.load(C.RESULTS_DIR / "curves.npz"))
    joint_angles(metrics, curves)
    gait_diagram()
    vertical_oscillation(metrics, curves)
    chronophotography()
    variability(metrics, curves)
    speed_relations(metrics)
    sensitivity(metrics)
    if SVG is None:
        print("wrote graphs/*.png, graphs/*.pdf")


def main_svg():
    global SVG
    from .svg_neutral import Exporter

    # the chronophotography is drawn white on black already: the site shows it without the negative
    SVG = Exporter("stride", C.GRAPHS_DIR / "svg", SITE, negate_except=("chronophotography",))
    main()
    SVG.finish("stride")


if __name__ == "__main__":
    main_svg() if "--svg-neutral" in sys.argv[1:] else main()
