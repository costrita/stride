"""Foot contacts, spatiotemporal metrics, gait cycles and symmetry.

Event detection (kinematic, no force plate). During stance the foot is planted: first the ankle
(heel side) or the ball touches down, and at push-off the heel rises while the ball stays put. So
for each foot the *contact speed* is the speed (in the sagittal plane) of whichever of its two
landmarks, ankle or ball, is moving slower, counting a landmark only while it is within
`CONTACT_HEIGHT` of its own ground level (its lowest height in the trial). The foot is in contact
while that speed is below `CONTACT_SPEED` (1 m/s, about 0.3 times the running speed). Foot strike
and toe-off are the threshold crossings, interpolated between frames. This is a variant of the
foot-velocity algorithm (O'Connor et al. 2007) adapted to running, where the swinging foot moves
at 2-7 m/s and drops below 1 m/s only in the last few centimetres before touchdown. The
threshold's effect on every metric is reported (`CONTACT_SPEED_SENSITIVITY`).

Definitions (Novacheck 1998; Cavanagh & Kram 1989):

* step: from a foot strike to the next strike of the other foot; stride = two steps (same foot)
* cadence = 60 / step time  (steps per minute)
* step length = forward distance between the ball positions of the two contacts (mid-contact)
* speed = stride length / stride time
* contact time = toe-off - foot strike; flight time = next strike (other foot) - toe-off
* duty factor = contact time / stride time
* vertical oscillation = pelvis max - min height within a step
* symmetry index SI = 100 · (L - R) / ((L + R) / 2)  (Robinson et al. 1987); 0 = symmetric
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from . import config as C
from .kinematics import Sagittal, joint_angles


@dataclass
class Contact:
    side: str  # "l" or "r"
    t_on: float  # s, foot strike (nan if the trial starts during this contact)
    t_off: float  # s, toe-off (nan if the trial ends during this contact)
    x: float  # m, forward position of the ball at mid-contact

    @property
    def complete(self) -> bool:
        return bool(np.isfinite(self.t_on) and np.isfinite(self.t_off))

    @property
    def duration(self) -> float:
        return self.t_off - self.t_on


def speed2d(xy: np.ndarray, fps: float) -> np.ndarray:
    return np.linalg.norm(np.gradient(xy, axis=0), axis=1) * fps


def contact_speed(s: Sagittal, side: str) -> np.ndarray:
    """Speed of the slower planted landmark (ankle or ball), inf when neither is near the ground."""
    out = []
    for lm in ("ankle", "ball"):
        p = s.xy[side + lm]
        v = speed2d(p, s.fps)
        near = p[:, 1] < p[:, 1].min() + C.CONTACT_HEIGHT
        out.append(np.where(near, v, np.inf))
    return np.minimum(*out)


def _crossing(c: np.ndarray, i: int, thr: float, fps: float) -> float:
    """Time where c crosses thr between frames i-1 and i (linear interpolation; inf counts as far above)."""
    a, b = c[i - 1], c[i]
    if not (np.isfinite(a) and np.isfinite(b)) or a == b:
        return i / fps
    return (i - 1 + (thr - a) / (b - a)) / fps


def detect_contacts(s: Sagittal, threshold: float = C.CONTACT_SPEED) -> list[Contact]:
    out = []
    for side in "lr":
        c = contact_speed(s, side)
        on = c < threshold
        # bridge short gaps, then drop short contacts
        idx = np.flatnonzero(np.diff(on.astype(int)))
        runs = np.split(np.arange(len(on)), idx + 1)
        for r in runs:
            if not on[r[0]] and r[0] > 0 and r[-1] < len(on) - 1 and len(r) / s.fps < C.MAX_GAP_S:
                on[r] = True
        idx = np.flatnonzero(np.diff(on.astype(int)))
        runs = np.split(np.arange(len(on)), idx + 1)
        for r in runs:
            if not on[r[0]]:
                continue
            starts_inside, ends_inside = r[0] > 0, r[-1] < len(on) - 1
            if starts_inside and ends_inside and len(r) / s.fps < C.MIN_CONTACT_S:
                continue
            t_on = _crossing(c, r[0], threshold, s.fps) if starts_inside else np.nan
            t_off = _crossing(c, r[-1] + 1, threshold, s.fps) if ends_inside else np.nan
            mid = r[len(r) // 2]
            out.append(Contact(side, t_on, t_off, float(s.xy[side + "ball"][mid, 0])))
    return sorted(out, key=lambda k: (np.nan_to_num(k.t_on, nan=-1.0), k.side))


def _interp(t: np.ndarray, y: np.ndarray, tq):
    return np.interp(tq, t, y)


def trial_metrics(s: Sagittal, contacts: list[Contact]) -> dict:
    """Per-event lists for one trial (each list entry is one step, contact, stride or cycle)."""
    t = s.t
    pel = s.xy["pelvis"]
    m = {k: [] for k in ("step_time", "step_length", "step_side", "vo", "contact_time", "contact_side",
                         "flight_time", "stride_time", "stride_length", "speed", "duty", "stride_side",
                         "toe_off_pct", "cycle_side")}
    m["cycles"] = {"l": [], "r": []}
    m["pelvis_speed"] = float((pel[-1, 0] - pel[0, 0]) / (t[-1] - t[0]))
    strikes = [k for k in contacts if np.isfinite(k.t_on)]
    for k in contacts:
        if k.complete:
            m["contact_time"].append(k.duration)
            m["contact_side"].append(k.side)
    # steps: consecutive strikes of alternating feet
    for a, b in zip(strikes, strikes[1:]):
        if a.side == b.side:
            continue
        m["step_time"].append(b.t_on - a.t_on)
        m["step_length"].append(b.x - a.x)
        m["step_side"].append(b.side)  # a "left step" ends with the left foot strike
        w = (t >= a.t_on) & (t <= b.t_on)
        m["vo"].append(float(pel[w, 1].max() - pel[w, 1].min()))
        if np.isfinite(a.t_off):
            m["flight_time"].append(b.t_on - a.t_off)
    # strides and cycles: consecutive strikes of the same foot
    angles = {side: joint_angles(s, side) for side in "lr"}
    for side in "lr":
        ss = [k for k in strikes if k.side == side]
        for a, b in zip(ss, ss[1:]):
            between = [k for k in strikes if k.side != side and a.t_on < k.t_on < b.t_on]
            if len(between) != 1:  # a missed contact would merge two strides
                continue
            T = b.t_on - a.t_on
            L = b.x - a.x
            m["stride_time"].append(T)
            m["stride_length"].append(L)
            m["speed"].append(L / T)
            m["stride_side"].append(side)
            if a.complete:
                m["duty"].append(a.duration / T)
                m["toe_off_pct"].append(100 * a.duration / T)
            tq = np.linspace(a.t_on, b.t_on, C.CYCLE_POINTS)
            m["cycles"][side].append({j: _interp(t, angles[side][j], tq) for j in ("hip", "knee", "ankle")}
                                     | {"toe_off_pct": 100 * a.duration / T if a.complete else np.nan})
            m["cycle_side"].append(side)
    return m


def symmetry_index(left: float, right: float) -> float:
    return float(100 * (left - right) / (0.5 * (left + right)))


def contacts_as_dicts(contacts: list[Contact]) -> list[dict]:
    return [asdict(k) for k in contacts]
