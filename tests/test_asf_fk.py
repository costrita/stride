"""Parser, units and forward kinematics."""

import numpy as np
import pytest

from stride import config as C
from stride.asf import euler, euler_batch, forward_kinematics, parse_amc, parse_asf, rest_pose

ASF = """# minimal test skeleton
:version 1.10
:name TEST
:units
  mass 1.0
  length 0.45
  angle deg
:root
   order TX TY TZ RX RY RZ
   axis XYZ
   position 0 0 0
   orientation 0 0 0
:bonedata
  begin
     id 1
     name femur
     direction 0 -1 0
     length 10
     axis 0 0 0  XYZ
    dof rx ry rz
    limits (-160.0 20.0)
           (-70.0 70.0)
           (-60.0 70.0)
  end
  begin
     id 2
     name tibia
     direction 0 -1 0
     length 10
     axis 0 0 0  XYZ
    dof rx
    limits (-10.0 170.0)
  end
:hierarchy
  begin
    root femur
    femur tibia
  end
"""


def amc(frames):
    lines = [":FULLY-SPECIFIED", ":DEGREES"]
    for i, (root, femur, tibia) in enumerate(frames, 1):
        lines += [str(i), "root " + " ".join(map(str, root)), "femur " + " ".join(map(str, femur)), f"tibia {tibia}"]
    return "\n".join(lines) + "\n"


@pytest.fixture
def toy(tmp_path):
    (tmp_path / "t.asf").write_text(ASF)
    return parse_asf(tmp_path / "t.asf"), tmp_path


def test_units_factor_matches_cmu_faq(toy):
    skel, _ = toy
    # CMU FAQ: (1.0/0.45)*2.54/100 = 0.056444 m per file unit
    assert skel.units_to_m == pytest.approx((1.0 / 0.45) * 2.54 / 100.0)
    assert skel.units_to_m == pytest.approx(0.056444, abs=1e-6)


def test_hierarchy_and_dof(toy):
    skel, _ = toy
    assert skel.order == ["femur", "tibia"]
    assert skel.bones["tibia"].parent == "femur"
    assert skel.bones["femur"].dof == ["rx", "ry", "rz"]
    assert skel.bones["tibia"].dof == ["rx"]


def test_fk_rest_pose_lengths_in_metres(toy):
    skel, _ = toy
    p = rest_pose(skel)
    k = skel.units_to_m
    assert np.allclose(p["femur"], [0, -10 * k, 0])
    assert np.allclose(p["tibia"], [0, -20 * k, 0])


def test_fk_knee_flexion_and_root_translation(toy):
    skel, d = toy
    (d / "t.amc").write_text(amc([([1, 2, 3, 0, 0, 0], [0, 0, 0], 90.0)]))
    m = forward_kinematics(skel, parse_amc(d / "t.amc"))
    k = skel.units_to_m
    assert np.allclose(m.positions["root"][0], np.array([1, 2, 3]) * k)
    # rx = +90 deg rotates the shank (0,-1,0) about +x to (0,0,-1)
    shank = m.positions["tibia"][0] - m.positions["femur"][0]
    assert np.allclose(shank / np.linalg.norm(shank), [0, 0, -1], atol=1e-12)
    assert np.linalg.norm(shank) == pytest.approx(10 * k)


def test_fk_preserves_bone_lengths_under_random_rotations(toy):
    skel, d = toy
    rng = np.random.default_rng(0)
    frames = [(list(rng.normal(size=3)) + list(rng.uniform(-90, 90, 3)), list(rng.uniform(-90, 90, 3)), float(rng.uniform(0, 150)))
              for _ in range(50)]
    (d / "t.amc").write_text(amc(frames))
    m = forward_kinematics(skel, parse_amc(d / "t.amc"))
    k = skel.units_to_m
    assert np.allclose(np.linalg.norm(m.positions["femur"] - m.positions["root"], axis=1), 10 * k)
    assert np.allclose(np.linalg.norm(m.positions["tibia"] - m.positions["femur"], axis=1), 10 * k)
    R = m.root_rotation
    assert np.allclose(R @ R.transpose(0, 2, 1), np.eye(3))


def test_euler_batch_matches_scalar():
    rng = np.random.default_rng(1)
    a = rng.uniform(-180, 180, (20, 3))
    for order in ("XYZ", "ZYX", "YXZ"):
        b = euler_batch(a, order)
        for i in range(len(a)):
            assert np.allclose(b[i], euler(a[i], order))


def test_euler_order_is_x_then_y_then_z():
    # XYZ = rotate about x first: Rz @ Ry @ Rx
    rx = euler([90, 0, 0]) @ np.array([0.0, 1.0, 0.0])
    assert np.allclose(rx, [0, 0, 1], atol=1e-12)
    ry_after = euler([0, 90, 0]) @ rx
    assert np.allclose(euler([90, 90, 0]) @ np.array([0.0, 1.0, 0.0]), ry_after)


cmu = pytest.mark.skipif(not (C.RAW_DIR / "35.asf").exists(), reason="CMU data not downloaded (make data)")


@cmu
@pytest.mark.parametrize("subject", ["09", "16", "35"])
def test_cmu_skeleton_limb_lengths_plausible(subject):
    skel = parse_asf(C.RAW_DIR / f"{subject}.asf")
    p = rest_pose(skel)
    thigh = np.linalg.norm(p["lfemur"] - p["lhipjoint"])
    shank = np.linalg.norm(p["ltibia"] - p["lfemur"])
    stature = p["head"][1] - min(p["ltoes"][1], p["lfoot"][1])
    # adult anthropometry (Winter, Biomechanics and Motor Control of Human Movement): thigh ~0.245 H, shank ~0.246 H
    assert 0.35 < thigh < 0.50 and 0.35 < shank < 0.50
    assert 1.4 < stature < 1.9  # floor to the head joint, a little below the top of the head
    assert abs(np.linalg.norm(p["rfemur"] - p["rhipjoint"]) - thigh) < 0.03  # left and right legs agree


@cmu
def test_cmu_run_moves_forward_at_running_speed():
    skel = parse_asf(C.RAW_DIR / "35.asf")
    m = forward_kinematics(skel, parse_amc(C.RAW_DIR / "35_21.amc"))
    r = m.positions["root"]
    v = np.linalg.norm(r[-1, [0, 2]] - r[0, [0, 2]]) / (m.n / C.FPS)
    assert 2.5 < v < 5.0  # m/s: only true if the units conversion is right
    assert 0.85 < r[:, 1].mean() < 1.15  # pelvis height above the floor, metres
    assert min(m.positions["lfoot"][:, 1].min(), m.positions["rfoot"][:, 1].min()) < 0.06  # the feet reach the floor
