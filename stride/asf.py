"""ASF/AMC motion-capture files: parser and forward kinematics.

An ASF file describes a skeleton: for each bone its rest direction (a unit vector in the world
frame), its length, a fixed "axis" rotation that defines its local frame, and its degrees of
freedom. An AMC file gives, frame by frame, the root translation and rotation and each bone's
rotation angles (in degrees, applied about the bone's local axes).

Units. CMU writes `:units length 0.45` in the ASF header. Lengths and root translations in both
files are inches multiplied by 0.45, so the factor to metres is

    (1 / 0.45) * 2.54 / 100 = 0.056444 m per file unit

(CMU FAQ, mocap.cs.cmu.edu/faqs.php). `units_to_m` below derives it from the header, so a file
with a different scale is converted correctly. World axes: y is up, x and z span the floor.

Forward kinematics follows the ASF convention used by the CMU viewer and the Acclaim spec:

    L_bone   = C · R(dof angles) · C⁻¹          (C: the bone's axis rotation, Euler order XYZ)
    G_bone   = G_parent · L_bone
    end_bone = end_parent + length · G_bone · direction

with R(rx, ry, rz) = Rz(rz) · Ry(ry) · Rx(rx) (rotations about the fixed axes x, then y, then z).
The root uses the same rule with its own axis and its 3 rotations, and is placed at its
translation. A bone's "end" is the joint at its distal end: femur end = knee, tibia end = ankle,
foot end = ball of the foot, toes end = toe tip.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

INCH_M = 0.0254


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


_ROT = {"x": rot_x, "y": rot_y, "z": rot_z}


def euler(angles_deg, order: str = "XYZ") -> np.ndarray:
    """Rotation matrix for angles about fixed axes applied in `order` (first letter first)."""
    m = np.eye(3)
    for a, ax in zip(np.deg2rad(angles_deg), order.lower()):
        m = _ROT[ax](a) @ m
    return m


def euler_batch(angles_deg: np.ndarray, order: str = "XYZ") -> np.ndarray:
    """Vectorised `euler` for angles of shape (n, 3): returns (n, 3, 3)."""
    n = angles_deg.shape[0]
    out = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
    for k, ax in enumerate(order.lower()):
        a = np.deg2rad(angles_deg[:, k])
        c, s = np.cos(a), np.sin(a)
        r = np.zeros((n, 3, 3))
        i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[ax]
        l = 3 - i - j
        r[:, l, l] = 1
        r[:, i, i] = c
        r[:, j, j] = c
        r[:, i, j] = -s
        r[:, j, i] = s
        out = r @ out
    return out


@dataclass
class Bone:
    name: str
    direction: np.ndarray  # unit vector, world frame, rest pose
    length: float  # file units
    axis: np.ndarray  # degrees
    axis_order: str
    dof: list[str] = field(default_factory=list)  # e.g. ["rx", "ry", "rz"]
    parent: str | None = None
    children: list[str] = field(default_factory=list)

    @property
    def C(self) -> np.ndarray:
        return euler(self.axis, self.axis_order)


@dataclass
class Skeleton:
    name: str
    length_scale: float  # the ASF ':units length' value
    angle_unit: str
    root_order: list[str]
    root_axis: str
    root_position: np.ndarray
    root_orientation: np.ndarray
    bones: dict[str, Bone]
    order: list[str]  # bones in parent-before-child order (root excluded)

    @property
    def units_to_m(self) -> float:
        """Metres per file unit: the files are in inches times the ':units length' scale."""
        return INCH_M / self.length_scale


def _tokens(line: str) -> list[str]:
    return line.replace("(", " ").replace(")", " ").split()


def parse_asf(path: str | Path) -> Skeleton:
    lines = [l.split("#", 1)[0].rstrip() for l in Path(path).read_text().splitlines()]
    lines = [l for l in lines if l.strip()]
    name, scale, angle = "", 1.0, "deg"
    root_order, root_axis = ["TX", "TY", "TZ", "RX", "RY", "RZ"], "XYZ"
    root_pos, root_ori = np.zeros(3), np.zeros(3)
    bones: dict[str, Bone] = {}
    section, i = None, 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith(":"):
            key, *rest = line.split()
            section = key
            if key == ":name" and rest:
                name = rest[0]
            i += 1
            continue
        tok = _tokens(line)
        if section == ":units":
            if tok[0] == "length":
                scale = float(tok[1])
            elif tok[0] == "angle":
                angle = tok[1]
        elif section == ":root":
            if tok[0] == "order":
                root_order = [t.upper() for t in tok[1:]]
            elif tok[0] == "axis":
                root_axis = tok[1].upper()
            elif tok[0] == "position":
                root_pos = np.array([float(t) for t in tok[1:4]])
            elif tok[0] == "orientation":
                root_ori = np.array([float(t) for t in tok[1:4]])
        elif section == ":bonedata" and tok[0] == "begin":
            b = dict(dof=[])
            i += 1
            while lines[i].strip() != "end":
                t = _tokens(lines[i])
                if t[0] == "name":
                    b["name"] = t[1]
                elif t[0] == "direction":
                    b["direction"] = np.array([float(x) for x in t[1:4]])
                elif t[0] == "length":
                    b["length"] = float(t[1])
                elif t[0] == "axis":
                    b["axis"] = np.array([float(x) for x in t[1:4]])
                    b["axis_order"] = t[4].upper() if len(t) > 4 else "XYZ"
                elif t[0] == "dof":
                    b["dof"] = [x.lower() for x in t[1:]]
                i += 1
            d = b["direction"]
            b["direction"] = d / np.linalg.norm(d) if np.linalg.norm(d) > 0 else d
            bones[b["name"]] = Bone(**b)
        elif section == ":hierarchy" and tok[0] not in ("begin", "end"):
            parent, *kids = tok
            for k in kids:
                bones[k].parent = parent
                if parent != "root":
                    bones[parent].children.append(k)
        i += 1
    # topological order from the root
    order, frontier = [], [n for n, b in bones.items() if b.parent == "root"]
    while frontier:
        n = frontier.pop(0)
        order.append(n)
        frontier.extend(bones[n].children)
    if angle not in ("deg", "degrees"):
        raise ValueError(f"only degree angles are supported, got {angle!r}")
    return Skeleton(name, scale, angle, root_order, root_axis, root_pos, root_ori, bones, order)


def parse_amc(path: str | Path) -> list[dict[str, np.ndarray]]:
    """Frames as {bone name: values}; values in file units (translations) and degrees."""
    frames: list[dict[str, np.ndarray]] = []
    cur: dict[str, np.ndarray] | None = None
    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(":"):
            continue
        tok = line.split()
        if len(tok) == 1 and tok[0].isdigit():
            cur = {}
            frames.append(cur)
            continue
        if cur is not None:
            cur[tok[0]] = np.array([float(x) for x in tok[1:]])
    return frames


@dataclass
class Motion:
    """Joint positions in metres, world frame (y up). positions[name] has shape (n_frames, 3)."""

    fps: float
    positions: dict[str, np.ndarray]
    root_rotation: np.ndarray  # (n, 3, 3) global rotation of the root (pelvis) frame

    @property
    def n(self) -> int:
        return len(self.root_rotation)


def forward_kinematics(skel: Skeleton, frames: list[dict[str, np.ndarray]], fps: float = 120.0) -> Motion:
    """Positions (metres) of the root and of every bone's distal joint, for every frame."""
    n = len(frames)
    k = skel.units_to_m
    root = np.array([f["root"] for f in frames])  # (n, 6)
    idx = {c: j for j, c in enumerate(skel.root_order)}
    trans = root[:, [idx["TX"], idx["TY"], idx["TZ"]]] * k
    rot = root[:, [idx["RX"], idx["RY"], idx["RZ"]]]
    C = euler(skel.root_orientation, skel.root_axis)
    G = {"root": C @ euler_batch(rot, "XYZ") @ C.T}
    P = {"root": trans}
    for name in skel.order:
        b = skel.bones[name]
        ang = np.zeros((n, 3))
        for j, d in enumerate(b.dof):
            if d in ("rx", "ry", "rz"):
                col = "xyz".index(d[1])
                ang[:, col] = [f[name][j] if name in f else 0.0 for f in frames]
        Cb = b.C
        G[name] = G[b.parent] @ (Cb @ euler_batch(ang, "XYZ") @ Cb.T)
        P[name] = P[b.parent] + (b.length * k) * (G[name] @ b.direction)
    return Motion(fps, P, G["root"])


def rest_pose(skel: Skeleton) -> dict[str, np.ndarray]:
    """Joint positions (metres) with all angles zero and the root at the origin."""
    m = forward_kinematics(skel, [{"root": np.zeros(6)}])
    return {k: v[0] for k, v in m.positions.items()}


def load(asf: str | Path, amc: str | Path, fps: float = 120.0) -> Motion:
    return forward_kinematics(parse_asf(asf), parse_amc(amc), fps)
