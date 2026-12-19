"""Sagittal-plane projection, filtering, resampling and joint angles.

Sagittal plane. Each trial is a straight run, so its heading e is the unit vector of the
pelvis's horizontal displacement from the first to the last frame. A point p (metres, y up) maps
to (forward, up) = ((p - p_root,0) · e, p_y): forward distance from where the pelvis started, and
height above the capture floor (y = 0).

Joint angles are measured in that plane and are zero in the ASF reference pose (standing
straight, feet flat), the usual clinical convention:

* hip   flexion  = thigh (hip -> knee) relative to the pelvis's down axis; + when the knee is forward
* knee  flexion  = thigh relative to shank (knee -> ankle); + when the knee bends
* ankle dorsiflexion = foot (ankle -> ball) relative to shank, minus the same angle in the
  reference pose; + when the toes come up toward the shin, - for plantarflexion

The CMU skeleton has no heel point: the "ankle" is the ankle joint centre and the "ball" is the
end of the foot bone (the metatarsal heads). The pelvis is the ASF root.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.signal import butter, filtfilt

from . import config as C
from .asf import Motion, Skeleton, rest_pose

# joints kept for the sagittal skeleton (CMU bone name -> joint at its distal end)
JOINTS = {
    "pelvis": "root",
    "lhip": "lhipjoint", "lknee": "lfemur", "lankle": "ltibia", "lball": "lfoot", "ltoe": "ltoes",
    "rhip": "rhipjoint", "rknee": "rfemur", "rankle": "rtibia", "rball": "rfoot", "rtoe": "rtoes",
    "chest": "upperback", "neck": "lowerneck", "head": "head",
    "lshoulder": "lclavicle", "lelbow": "lhumerus", "lwrist": "lradius",
    "rshoulder": "rclavicle", "relbow": "rhumerus", "rwrist": "rradius",
}
# segments drawn for the stick figure
BONES = [
    ("pelvis", "lhip"), ("lhip", "lknee"), ("lknee", "lankle"), ("lankle", "lball"), ("lball", "ltoe"),
    ("pelvis", "rhip"), ("rhip", "rknee"), ("rknee", "rankle"), ("rankle", "rball"), ("rball", "rtoe"),
    ("pelvis", "chest"), ("chest", "neck"), ("neck", "head"),
    ("neck", "lshoulder"), ("lshoulder", "lelbow"), ("lelbow", "lwrist"),
    ("neck", "rshoulder"), ("rshoulder", "relbow"), ("relbow", "rwrist"),
]


def lowpass(x: np.ndarray, fps: float, cutoff: float = C.LOWPASS_HZ) -> np.ndarray:
    """4th-order zero-lag Butterworth along axis 0 (filtfilt, so 2nd order applied twice)."""
    b, a = butter(2, cutoff / (fps / 2))
    return filtfilt(b, a, x, axis=0, padtype="odd", padlen=min(36, len(x) - 1))


def resample(x: np.ndarray, fps_in: float, fps_out: float) -> np.ndarray:
    """Resample along axis 0 to a fixed rate with a cubic spline (same start, same duration or shorter)."""
    n = len(x)
    t_in = np.arange(n) / fps_in
    t_out = np.arange(0, t_in[-1] + 1e-9, 1 / fps_out)
    return CubicSpline(t_in, x, axis=0)(t_out)


def heading(motion: Motion) -> np.ndarray:
    r = motion.positions["root"]
    d = np.array([r[-1, 0] - r[0, 0], r[-1, 2] - r[0, 2]])
    return d / np.linalg.norm(d)


@dataclass
class Sagittal:
    """A trial in the sagittal plane, low-pass filtered. xy[name] has shape (n, 2): (forward, up) in metres."""

    fps: float
    xy: dict[str, np.ndarray]
    pelvis_down: np.ndarray  # (n, 2) unit vector of the pelvis's down axis in the plane
    lateral: dict[str, np.ndarray]  # (n,) out-of-plane coordinate, for checks
    ankle_ref: dict[str, float]  # reference-pose angle between shank and foot (degrees), per side

    @property
    def n(self) -> int:
        return len(self.pelvis_down)

    @property
    def t(self) -> np.ndarray:
        return np.arange(self.n) / self.fps


def sagittal(motion: Motion, skel: Skeleton, filtered: bool = True) -> Sagittal:
    e = heading(motion)
    lat = np.array([-e[1], e[0]])
    r0 = motion.positions["root"][0]
    xy, side = {}, {}
    for name, bone in JOINTS.items():
        p = motion.positions[bone]
        q = np.stack([(p[:, 0] - r0[0]) * e[0] + (p[:, 2] - r0[2]) * e[1], p[:, 1]], axis=1)
        xy[name] = lowpass(q, motion.fps) if filtered else q
        side[name] = (p[:, 0] - r0[0]) * lat[0] + (p[:, 2] - r0[2]) * lat[1]
    down3 = motion.root_rotation @ np.array([0.0, -1.0, 0.0])
    down = np.stack([down3[:, 0] * e[0] + down3[:, 2] * e[1], down3[:, 1]], axis=1)
    if filtered:
        down = lowpass(down, motion.fps)
    down /= np.linalg.norm(down, axis=1, keepdims=True)
    rp = rest_pose(skel)
    ref = {}
    for k in "lr":  # reference angle in the subject's own sagittal plane (rest pose faces +z, y up)
        shank0, foot0 = rp[k + "tibia"] - rp[k + "femur"], rp[k + "foot"] - rp[k + "tibia"]
        a = _seg_angle(np.array([[foot0[2], foot0[1]], [shank0[2], shank0[1]]]))
        ref[k] = float(a[0] - a[1])
    return Sagittal(motion.fps, xy, down, side, ref)


def _seg_angle(v: np.ndarray) -> np.ndarray:
    """Angle (degrees) of a 2D segment vector from straight down, + toward forward."""
    return np.degrees(np.arctan2(v[:, 0], -v[:, 1]))


def wrap180(a):
    return (np.asarray(a) + 180.0) % 360.0 - 180.0


def joint_angles(s: Sagittal, side: str) -> dict[str, np.ndarray]:
    """Hip flexion, knee flexion and ankle dorsiflexion (degrees) for side 'l' or 'r'."""
    hip, knee, ankle, ball = (s.xy[side + j] for j in ("hip", "knee", "ankle", "ball"))
    th, sh, ft = _seg_angle(knee - hip), _seg_angle(ankle - knee), _seg_angle(ball - ankle)
    pel = _seg_angle(s.pelvis_down)
    return {
        "hip": wrap180(th - pel),
        "knee": wrap180(th - sh),
        "ankle": wrap180(ft - sh - s.ankle_ref[side]),
    }
