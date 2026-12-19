"""Run the gait analysis on every group of trials (python -m stride.analyse).

Writes results/metrics.json (headline numbers, per-trial table, symmetry, sensitivity to the
contact threshold, literature comparison) and results/curves.npz (gait-cycle curves and per-stride
values behind the figures).
"""

from __future__ import annotations

import json

import numpy as np

from . import config as C
from .asf import forward_kinematics, parse_amc, parse_asf
from .gait import detect_contacts, symmetry_index, trial_metrics
from .kinematics import sagittal

JOINT_NAMES = ("hip", "knee", "ankle")

# Typical values for recreational running, with sources (see docs/refs.bib).
# Malisoux et al. 2023: 860 recreational runners, instrumented treadmill, preferred speed
# 9.9 +- 1.5 km/h; their regression slopes on speed are used to adjust the means to our speed.
MALISOUX = {
    "speed_kmh": 9.9,
    "contact_time_s": (0.289, 0.035, -0.0173),  # mean, SD, slope per km/h
    "duty_factor": (0.39, 0.04, -0.0163),
    "cadence_spm": (164.0, 9.0, 3.07),
    "step_length_m": (1.00, 0.14, 0.083),
    "vertical_oscillation_m": (0.077, 0.012, 0.0),  # centre of mass from force data; no speed term in their model
}
LITERATURE = {
    "cadence_spm": "172.6 +- 8.8 steps/min at a preferred 2.9 +- 0.5 m/s, 45 recreational runners (Heiderscheit et al. 2011)",
    "stride": "over 3.15-4.12 m/s, stride frequency rises only 4 % while stride length rises 28 % (Cavanagh & Kram 1989)",
    "toe_off_pct": "toe-off at 39 % of the cycle in running, 36 % in sprinting, 22 % in elite sprinters (Novacheck 1998)",
    "knee": "running: about 45 deg peak stance flexion, extends to about 25 deg in propulsion, about 90 deg peak swing flexion; sprinting 105 deg (Novacheck 1998)",
}


def mean_sd(v) -> dict:
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return {"mean": float(v.mean()), "sd": float(v.std(ddof=1)) if len(v) > 1 else 0.0, "n": int(len(v))}


def load_group(key: str, threshold: float = C.CONTACT_SPEED):
    g = C.GROUPS[key]
    skel = parse_asf(C.RAW_DIR / f"{g['subject']}.asf")
    out = []
    for tr in g["trials"]:
        motion = forward_kinematics(skel, parse_amc(C.RAW_DIR / f"{g['subject']}_{tr}.amc"), C.FPS)
        sag = sagittal(motion, skel)
        contacts = detect_contacts(sag, threshold)
        out.append((tr, skel, motion, sag, contacts, trial_metrics(sag, contacts)))
    return out


def pool(trials) -> dict:
    m: dict = {}
    for *_, tm in trials:
        for k, v in tm.items():
            if isinstance(v, list):
                m.setdefault(k, []).extend(v)
        for side in "lr":
            m.setdefault("cycles_" + side, []).extend(tm["cycles"][side])
    return m


def cycle_features(cyc: dict) -> dict:
    """Key angles of one gait cycle (degrees)."""
    to = cyc["toe_off_pct"]
    k, h, a = cyc["knee"], cyc["hip"], cyc["ankle"]
    i_to = int(round(to)) if np.isfinite(to) else 30
    return {
        "knee_at_strike": k[0],
        "knee_peak_stance": k[: i_to + 1].max(),
        "knee_peak_swing": k[i_to:].max(),
        "knee_at_toe_off": k[i_to],
        "hip_at_strike": h[0],
        "hip_peak_flexion": h.max(),
        "hip_peak_extension": h.min(),
        "ankle_at_strike": a[0],
        "ankle_peak_dorsiflexion": a[: i_to + 1].max(),
        "ankle_peak_plantarflexion": a.min(),
    }


def summarise(key: str, trials) -> tuple[dict, dict]:
    p = pool(trials)
    step = np.array(p["step_time"])
    res = {
        "label": C.GROUPS[key]["label"],
        "subject": C.GROUPS[key]["subject"],
        "trials": [t[0] for t in trials],
        "n_steps": len(step),
        "n_strides": len(p["stride_time"]),
        "n_contacts": len(p["contact_time"]),
        "speed_m_s": mean_sd([t[-1]["pelvis_speed"] for t in trials]),
        "stride_speed_m_s": mean_sd(p["speed"]),
        "cadence_spm": mean_sd(60.0 / step),
        "step_time_s": mean_sd(step),
        "step_length_m": mean_sd(p["step_length"]),
        "stride_time_s": mean_sd(p["stride_time"]),
        "stride_length_m": mean_sd(p["stride_length"]),
        "contact_time_s": mean_sd(p["contact_time"]),
        "flight_time_s": mean_sd(p["flight_time"]),
        "duty_factor": mean_sd(p["duty"]),
        "toe_off_pct": mean_sd(p["toe_off_pct"]),
        "vertical_oscillation_m": mean_sd(p["vo"]),
    }
    res["cv_pct"] = {k: 100 * res[k]["sd"] / res[k]["mean"] for k in
                     ("stride_time_s", "stride_length_m", "step_time_s", "step_length_m", "contact_time_s")}
    # joint angles over the cycle, both sides pooled
    cycles = p["cycles_l"] + p["cycles_r"]
    feats = [cycle_features(c) for c in cycles]
    res["n_cycles"] = {"l": len(p["cycles_l"]), "r": len(p["cycles_r"])}
    res["angles_deg"] = {k: mean_sd([f[k] for f in feats]) for k in feats[0]}
    # symmetry: left vs right
    side = {k: np.array(p[k + "_side"]) for k in ("step", "contact", "stride")}
    sym = {}
    for name, vals, sides in (
        ("step_time_s", step, side["step"]),
        ("step_length_m", np.array(p["step_length"]), side["step"]),
        ("contact_time_s", np.array(p["contact_time"]), side["contact"]),
        ("vertical_oscillation_m", np.array(p["vo"]), side["step"]),
    ):
        L, R = vals[sides == "l"], vals[sides == "r"]
        if len(L) and len(R):
            sym[name] = {"left": float(L.mean()), "right": float(R.mean()), "si_pct": symmetry_index(L.mean(), R.mean()),
                         "n_left": int(len(L)), "n_right": int(len(R))}
    for feat in ("knee_peak_stance", "knee_peak_swing", "hip_peak_flexion", "hip_peak_extension", "ankle_peak_plantarflexion"):
        L = np.array([cycle_features(c)[feat] for c in p["cycles_l"]])
        R = np.array([cycle_features(c)[feat] for c in p["cycles_r"]])
        if len(L) and len(R):
            # angles can be near zero or negative, so report the difference in degrees, not a ratio
            sym[feat + "_deg"] = {"left": float(L.mean()), "right": float(R.mean()), "diff_deg": float(L.mean() - R.mean()),
                                  "n_left": int(len(L)), "n_right": int(len(R))}
    res["symmetry"] = sym
    # literature, adjusted to this group's speed with Malisoux et al.'s regression slopes
    v_kmh = res["speed_m_s"]["mean"] * 3.6
    res["reference"] = {k: {"mean": mu + slope * (v_kmh - MALISOUX["speed_kmh"]), "sd": sd}
                        for k, (mu, sd, slope) in ((k, v) for k, v in MALISOUX.items() if k != "speed_kmh")}
    curves = {}
    for j in JOINT_NAMES:
        a = np.array([c[j] for c in cycles])
        curves[f"{key}_{j}_mean"] = a.mean(0)
        curves[f"{key}_{j}_sd"] = a.std(0, ddof=1)
        curves[f"{key}_{j}_all"] = a
    curves[f"{key}_toe_off_pct"] = np.array([c["toe_off_pct"] for c in cycles])
    for k in ("stride_time", "stride_length", "step_time", "step_length", "contact_time", "vo"):
        curves[f"{key}_{k}"] = np.array(p[k])
    return res, curves


def per_trial(key: str, trials) -> list[dict]:
    rows = []
    for tr, *_, contacts, tm in trials:
        st = np.array(tm["step_time"])
        rows.append({
            "group": key, "trial": f"{C.GROUPS[key]['subject']}_{tr}",
            "speed_m_s": tm["pelvis_speed"],
            "cadence_spm": float(60 / st.mean()) if len(st) else None,
            "step_length_m": float(np.mean(tm["step_length"])) if tm["step_length"] else None,
            "contact_time_s": float(np.mean(tm["contact_time"])) if tm["contact_time"] else None,
            "vertical_oscillation_m": float(np.mean(tm["vo"])) if tm["vo"] else None,
            "n_contacts": len(contacts), "n_steps": len(st), "n_strides": len(tm["stride_time"]),
        })
    return rows


def sensitivity() -> dict:
    """Group means of the event-based metrics for each contact-speed threshold."""
    out = {}
    for thr in C.CONTACT_SPEED_SENSITIVITY:
        row = {}
        for key in C.GROUPS:
            p = pool(load_group(key, thr))
            row[key] = {
                "contact_time_s": float(np.mean(p["contact_time"])),
                "duty_factor": float(np.mean(p["duty"])),
                "cadence_spm": float(np.mean(60 / np.array(p["step_time"]))),
                "step_length_m": float(np.mean(p["step_length"])),
                "n_steps": len(p["step_time"]),
            }
        out[f"{thr:.1f}"] = row
    return out


def demo_cycle_trial():
    """The demo trial with its sagittal data and contacts (used by plots and export)."""
    s, t = C.DEMO_TRIAL
    for key, g in C.GROUPS.items():
        if g["subject"] == s and t in g["trials"]:
            for tr, skel, motion, sag, contacts, tm in load_group(key):
                if tr == t:
                    return key, skel, motion, sag, contacts, tm
    raise KeyError(C.DEMO_TRIAL)


def main():
    C.RESULTS_DIR.mkdir(exist_ok=True)
    groups, curves, trials_table = {}, {}, []
    for key in C.GROUPS:
        trials = load_group(key)
        res, cur = summarise(key, trials)
        groups[key] = res
        curves |= cur
        trials_table += per_trial(key, trials)
        print(f"{key}: v={res['speed_m_s']['mean']:.2f} m/s  cadence={res['cadence_spm']['mean']:.1f}  "
              f"contact={res['contact_time_s']['mean']*1000:.0f} ms  DF={res['duty_factor']['mean']:.3f}  "
              f"VO={res['vertical_oscillation_m']['mean']*100:.1f} cm  strides={res['n_strides']}")
    metrics = {
        "data": {
            "source": "CMU Graphics Lab Motion Capture Database, mocap.cs.cmu.edu",
            "acknowledgment": "The data used in this project was obtained from mocap.cs.cmu.edu. "
                              "The database was created with funding from NSF EIA-0196217.",
            "fps": C.FPS,
            "units_to_m": 0.0254 / 0.45,
        },
        "method": {
            "lowpass_hz": C.LOWPASS_HZ, "contact_speed_m_s": C.CONTACT_SPEED,
            "contact_height_m": C.CONTACT_HEIGHT, "min_contact_s": C.MIN_CONTACT_S, "max_gap_s": C.MAX_GAP_S,
        },
        "groups": groups,
        "trials": trials_table,
        "sensitivity_contact_speed": sensitivity(),
        "literature": LITERATURE,
        "demo_trial": "_".join(C.DEMO_TRIAL),
    }
    (C.RESULTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=1, allow_nan=False) + "\n")
    np.savez_compressed(C.RESULTS_DIR / "curves.npz", **curves)
    print("wrote results/metrics.json, results/curves.npz")


if __name__ == "__main__":
    main()
