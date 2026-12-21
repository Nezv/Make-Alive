"""P336 Gear Wave One: items, sources and fit settings (plain Python: Blender and system Python)."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assets/garments/wave5'
WORK = ROOT / 'work/gated/P336'
SRC_ZIP = ROOT / 'work/gated/verify/P332/gear_review.zip'
SRC = WORK / 'src'
RIG = {'F': ROOT / 'models/dice/her_rig.blend', 'M': ROOT / 'models/dice_male/his_rig.blend'}
POLO = {'F': ROOT / 'assets/garments/wave3/polo/polo_F_master.blend',
        'M': ROOT / 'assets/garments/wave3/polo/polo_M_master.blend'}
POSES = ROOT / 'work/gated/P258_fit'
SHARE = [1.0, 0.5, 0.25, 0.125]

# scale: metres of source model per metre of survivor (body frame). reach: cuff past the wrist joint, m.
ITEMS = {
    'jacket': dict(kind='jacket', cap='Jacket', src='Jacket.glb', title='Military field jacket',
                   scale={'F': 1.00, 'M': 1.04}, clear_body=0.010, clear_polo=0.007),
    'vest_0_0': dict(kind='vest', cap='Vest_0_0', src='Vest_0_0.glb', title='Harness vest with pouch', ease=1.10),
    'vest_0_1': dict(kind='vest', cap='Vest_0_1', src='Vest_0_1.glb', title='MOLLE tactical vest', ease=1.10),
    'vest_1_0': dict(kind='vest', cap='Vest_1_0', src='Vest_1_0.glb', title='Tactical vest with pouches', ease=1.10),
    'vest_1_1': dict(kind='vest', cap='Vest_1_1', src='Vest_1_1.glb', title='Plain plate carrier', ease=1.10),
    'vest_2_0': dict(kind='vest', cap='Vest_2_0', src='Vest_2_0.glb', title='POLICE vest', ease=1.10),
    'vest_2_1': dict(kind='vest', cap='Vest_2_1', src='Vest_2_1.glb', title='Vest with side pouches', ease=1.10),
    'backpack': dict(kind='backpack', cap='Backpack', src='Backpack.glb', title='Trekking backpack',
                     bone='spine_03', scale={'F': 0.60, 'M': 0.66}, clear_body=0.008),
}
VEST_ATLAS = '1e407d81'          # the six vests share the one Tripo atlas (source image names start with this)


def ensure_src():
    SRC.mkdir(parents=True, exist_ok=True)
    if not (SRC / 'Jacket.glb').exists():
        with zipfile.ZipFile(SRC_ZIP) as z:
            for n in z.namelist():
                if n.lower().endswith('.glb'):
                    (SRC / Path(n).name).write_bytes(z.read(n))
