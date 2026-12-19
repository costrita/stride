"""Sagittal angles, resampling, event detection and metrics."""

import numpy as np
import pytest

from stride import config as C
from stride.gait import Contact, detect_contacts, symmetry_index, trial_metrics
from stride.kinematics import Sagittal, joint_angles, resample, sagittal


def _sag(n, fps=120.0, **xy):
    base = {k: np.zeros((n, 2)) for k in ("pelvis", "lhip", "lknee", "lankle", "lball", "rhip", "rknee", "rankle", "rball")}
    base.update(xy)
    down = np.tile([0.0, -1.0], (n, 1))
    return Sagittal(fps, base, down, {k: np.zeros(n) for k in base}, {"l": 90.0, "r": 90.0})


def test_joint_angles_signs():
    # thigh 30 deg forward, shank vertical, foot horizontal forward
    th = np.radians(30)
    hip = np.array([[0.0, 1.0]])
    knee = hip + 0.4 * np.array([[np.sin(th), -np.cos(th)]])
    ankle = knee + [[0.0, -0.4]]
    ball = ankle + [[0.15, 0.0]]
    s = _sag(1, lhip=hip, lknee=knee, lankle=ankle, lball=ball)
    a = joint_angles(s, "l")
    assert a["hip"][0] == pytest.approx(30)  # knee in front of the hip: flexion
    assert a["knee"][0] == pytest.approx(30)  # shank behind the thigh line: flexion
    assert a["ankle"][0] == pytest.approx(0)  # foot at 90 deg to the shank = reference
    s.xy["lball"] = ankle + [[0.15 * np.cos(0.3), 0.15 * np.sin(0.3)]]  # toes up
    assert joint_angles(s, "l")["ankle"][0] == pytest.approx(np.degrees(0.3))  # dorsiflexion positive


def test_resample_fixed_rate_preserves_smooth_signal():
    t = np.arange(121) / 120
    x = np.sin(2 * np.pi * 1.5 * t)
    y = resample(x, 120, 60)
    assert len(y) == 61
    assert np.allclose(y, np.sin(2 * np.pi * 1.5 * np.arange(61) / 60), atol=1e-4)


def test_symmetry_index():
    assert symmetry_index(1.0, 1.0) == 0
    assert symmetry_index(1.1, 0.9) == pytest.approx(20.0)
    assert symmetry_index(0.9, 1.1) == pytest.approx(-20.0)


def _synthetic_run(v=3.5, f_step=2.75, duty=0.35, fps=120.0, T=2.0):
    """Feet that are planted (speed 0, on the floor) during contact and swing forward otherwise."""
    t = np.arange(int(T * fps)) / fps
    stride = 2 / f_step
    xy = {}
    events = []
    for side, phase in (("l", 0.0), ("r", 0.5)):
        x = np.zeros_like(t)
        y = np.zeros_like(t)
        for i, ti in enumerate(t):
            u = ((ti / stride) - phase) % 1.0
            k = np.floor((ti / stride) - phase)
            x0 = v * stride * (k + phase)  # foot position during the k-th contact
            if u < duty:
                x[i], y[i] = x0, 0.0
            else:
                w = (u - duty) / (1 - duty)
                x[i] = x0 + v * stride * (0.5 - 0.5 * np.cos(np.pi * w))
                y[i] = 0.25 * np.sin(np.pi * w)
        xy[side + "ankle"] = np.stack([x, y + 0.07], 1)
        xy[side + "ball"] = np.stack([x + 0.15, y + 0.03], 1)
        xy[side + "hip"] = np.stack([v * t, np.full_like(t, 0.9)], 1)
        xy[side + "knee"] = np.stack([v * t, np.full_like(t, 0.5)], 1)
    xy["pelvis"] = np.stack([v * t, 1.0 + 0.04 * np.cos(2 * np.pi * f_step * t)], 1)
    return _sag(len(t), fps, **xy), stride


def test_detects_contacts_and_metrics_on_synthetic_run():
    s, stride = _synthetic_run()
    cs = detect_contacts(s)
    complete = [k for k in cs if k.complete]
    assert len(complete) >= 4
    for k in complete:  # contact time = duty * stride within about a frame
        assert k.duration == pytest.approx(0.35 * stride, abs=2.5 / s.fps)
    m = trial_metrics(s, cs)
    assert 60 / np.mean(m["step_time"]) == pytest.approx(60 * 2.75, rel=0.01)  # cadence, steps/min
    assert np.mean(m["speed"]) == pytest.approx(3.5, rel=0.01)
    assert np.mean(m["step_length"]) == pytest.approx(3.5 / 2.75, rel=0.01)
    assert np.mean(m["vo"]) == pytest.approx(0.08, abs=0.003)
    assert np.mean(m["duty"]) == pytest.approx(0.35, abs=0.02)
    assert set(m["step_side"]) == {"l", "r"}


def test_contact_dataclass():
    k = Contact("l", 0.1, 0.35, 1.0)
    assert k.complete and k.duration == pytest.approx(0.25)
    assert not Contact("r", np.nan, 0.2, 0.0).complete


cmu = pytest.mark.skipif(not (C.RAW_DIR / "35.asf").exists(), reason="CMU data not downloaded (make data)")


@cmu
def test_sagittal_knee_angle_matches_raw_tibia_rotation():
    from stride.asf import forward_kinematics, parse_amc, parse_asf

    skel = parse_asf(C.RAW_DIR / "35.asf")
    frames = parse_amc(C.RAW_DIR / "35_21.amc")
    m = forward_kinematics(skel, frames)
    s = sagittal(m, skel, filtered=False)
    knee = joint_angles(s, "l")["knee"]
    rx = np.array([f["ltibia"][0] for f in frames])  # the tibia's only degree of freedom is flexion
    assert np.max(np.abs(knee - rx)) < 3.0  # the planar projection loses only a little


@cmu
def test_cmu_trial_events_are_plausible():
    from stride.analyse import load_group

    for tr, skel, motion, sag, contacts, tm in load_group("S35"):
        assert all(0.12 < k.duration < 0.35 for k in contacts if k.complete)
        assert all(0.3 < st < 0.45 for st in tm["step_time"])
        assert abs(sag.lateral["pelvis"][-1]) < 0.1  # straight run: heading is well defined
