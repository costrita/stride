"""Paths, the CMU trials analysed, and the analysis constants (all in one place)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "cmu"  # downloaded ASF/AMC files (git-ignored)
RESULTS_DIR = ROOT / "results"
GRAPHS_DIR = ROOT / "graphs"
EXPORT_DIR = ROOT / "export"
WEB_DIR = ROOT / "web"

CMU_BASE = "http://mocap.cs.cmu.edu/subjects"
FPS = 120.0  # capture rate of every trial used here (Vicon MX-40, 120 Hz)

# Groups compared in the analysis. Every trial is one straight overground pass through the
# 3 m x 8 m capture volume, about 1.1-1.6 s long, so a trial holds two strides at most and the
# strides of a group are pooled across its trials. 09_10 is excluded: it is not a straight run
# (its path is 2.2 m long for 5.4 m travelled). 16_55/56 are excluded: speed changes within the trial.
GROUPS = {
    "S09": {"subject": "09", "label": "Subject 09, run", "trials": ["01", "02", "03", "04", "05", "06", "07", "08", "09", "11"]},
    "S35": {"subject": "35", "label": "Subject 35, run/jog", "trials": ["17", "18", "19", "20", "21", "22", "23", "24", "25", "26"]},
    "S16j": {"subject": "16", "label": "Subject 16, jog", "trials": ["35", "36"]},
    "S16r": {"subject": "16", "label": "Subject 16, run", "trials": ["45", "46"]},
}

# The run exported for the web demo. Its first left stride is made periodic for looping; of the
# subject 35 strides it has the smallest mismatch between its first and last pose (31 mm).
DEMO_TRIAL = ("35", "17")

# SHA-256 of every downloaded file (checked by `python -m stride.fetch`)
SHA256 = {
    "09.asf": "be10dbce393fd60a2d322410032d618757afcc5bb2f7a508d887c5b0213f1897",
    "09_01.amc": "02c94e8c2d4d2ff05f9a784f06403700c2c9d7caedd9bd92b50284d1a05f2bee",
    "09_02.amc": "9e618b1c3897776e98485ad01509708b1e5190c76fc630ad6db9ccb12529b927",
    "09_03.amc": "2d2114dcc00c3e4d5f08b95e36a7e82883804d3dcfbcb1a4a5c976eebbc538b1",
    "09_04.amc": "8dab7838b13302ba49183cb506c25832d9ae398c229c690a6cdb580551064771",
    "09_05.amc": "291760ca4a0ad482400233e56862df39fb7de7018bbe16ad4657ff52cbf3b992",
    "09_06.amc": "d181d43ca32c8c2b3906f796e7670c8c679aa1767184d3a919540e7bb6d7382f",
    "09_07.amc": "123e5ebb29f428a6048a4bca264dcdae09d25d383bb8aed435fd32935c8bd2c9",
    "09_08.amc": "2529ea372b5604c0ba88aa0dfc52f0e52485d3072c70e3045fc70c137937ccfe",
    "09_09.amc": "7185ba29118fa01809e61a6a1e61c90d1ee5926f46d62977ba7ecee87e3a0a91",
    "09_11.amc": "061415f9a707270f9ad570ca904bb0478f02080a960811d6d47a3c104fd9de4b",
    "16.asf": "2323f876564610f84bfbec9b90b8ebffb57515673b7f4a45b0fb0849af465bdb",
    "16_35.amc": "28e83b8ee8ff46e15cb7d41d5e77faaefe3e06cf165f05fb18dd348457bdf387",
    "16_36.amc": "d0b511189db92f754c63a3cf0d93b71ebd67cea8b657f57d722c48b9896ba5a9",
    "16_45.amc": "072d63ac1df9e0a849b9ae1d4b1ad6607433849dad14f08f993c12bfc25ac2cf",
    "16_46.amc": "0323c44d6e0772ff241b554a9f5aa4fe0246935e835e375715936e28bdd44aae",
    "35.asf": "2a8e2eda3c0d7d828566b2a9a8ab36b2b8b3864110574e8b73c8f069fded416c",
    "35_17.amc": "8096cd53878242dbc35e987288cef6ae81d4e1c0e207086639bbed5cc06c8fee",
    "35_18.amc": "b83673d6f66b56eef95beda511ebca7ae9c759c1a1694c852bc602623430aa42",
    "35_19.amc": "f7b771807befc5c353d3df94ee302faef03803d3598b97de583aeb1df5e12081",
    "35_20.amc": "3b5fe500fac72ee62628701f78bd8069a146a556acbe6e08285732a008c3d62f",
    "35_21.amc": "a95e370259c4b7a903e1eab5cfccc644be3efdbbb9eb785372ea26f283630537",
    "35_22.amc": "00d8356c0ce02a2b75b7dcda190a69a27e1623c84a331c3ba9b09c61f1849cc1",
    "35_23.amc": "9a7e75286fa965cecd207784af21273e816131fbae18e267077729250093a832",
    "35_24.amc": "29059fb2c15493983e4dccdf45453a495fb567dd28ff36cc1a0dbc02ad409445",
    "35_25.amc": "7cca56f15efb2429bb5eac42a6615a3769d983c1128fe1dba60ddb4ab3ba8c91",
    "35_26.amc": "6b70df3b3332aff5796e81d8bfe52f828cca17c05bf523b681efda0d0430e2fd",
}

# Signal processing and event detection
LOWPASS_HZ = 12.0  # 4th-order zero-lag Butterworth on joint positions before differentiation
CONTACT_SPEED = 1.0  # m/s: a foot is in contact when its slowest landmark (ankle or ball) moves slower than this
CONTACT_SPEED_SENSITIVITY = (0.6, 0.8, 1.0, 1.2, 1.4)  # thresholds tried in the sensitivity analysis
CONTACT_HEIGHT = 0.05  # m above the landmark's own ground level: rules out slow moments in swing
MIN_CONTACT_S = 0.08  # shorter "contacts" are discarded as noise
MAX_GAP_S = 0.025  # shorter breaks inside a contact are bridged
CYCLE_POINTS = 101  # gait cycle normalised to 0, 1, ..., 100 %
WEB_FPS = 60.0  # frame rate of the exported demo run
