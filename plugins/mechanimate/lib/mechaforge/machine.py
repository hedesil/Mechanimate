"""mecha.json of the machine being worked on, as plain names. One Blender process works on one machine: the folder in MECHA_DIR."""
import json
import os
from . import contract
from .mathkit import V

DIR = os.environ['MECHA_DIR']
OUT = os.path.join(DIR, 'renders')


class Numbers(dict):
    """A group of mecha.json. A missing number is an error that names it, never a silent default."""
    def __init__(self, data, path):
        super().__init__((k, Numbers(v, '%s.%s' % (path, k)) if isinstance(v, dict) else v) for k, v in data.items() if not k.startswith('_'))
        self.path = path

    def __getitem__(self, k):
        if k not in self:
            raise KeyError('mecha.json has no %s.%s' % (self.path, k))
        return super().__getitem__(k)

    __getattr__ = __getitem__


with open(os.path.join(DIR, 'mecha.json'), encoding='utf-8') as f:
    DATA = Numbers(json.load(f), 'mecha')
NAME = DATA.name
HEIGHT = DATA.height
K = HEIGHT / DATA.authored_height             # shapes and numbers are written for authored_height and scaled once
J = {k: tuple(v) for k, v in DATA.joints.items()}
L_THIGH, L_SHIN, L_UARM, L_FARM = (DATA.limbs[k] for k in ('thigh', 'shin', 'upperarm', 'forearm'))
TOE_J = tuple(DATA.foot.toe_hinge)            # toe hinge from the ankle
HEEL_Y = DATA.foot.heel                       # ankle to the back edge of the sole
ARM_REST = DATA.arms
HAND = DATA.hand
FINGERS = HAND.get('fingers') or {}           # name -> [position along the palm, length factor]; empty: one mitten bone
HS = HAND.scale
BONES_EXTRA = DATA.get('bones') or []
for _b in BONES_EXTRA:
    if 'at' in _b:
        J[_b['name'].rstrip('*').rstrip('_')] = tuple(_b['at'])
STRIDE = contract.stride(DATA)                # its metres are real ones
KNEE = DATA.get('knee', 'front')               # the way the knee points: front, or back for a reverse-jointed leg
if KNEE not in ('front', 'back'):
    raise ValueError('mecha.json: knee must be front or back')
BEND = 1 if KNEE == 'front' else -1
FOOT_YAW, KNEE_YAW = DATA.foot.yaw, DATA.foot.knee_yaw * BEND      # a knee at the back goes outwards when the leg turns inwards
Jv = {k: V(*v) * K for k, v in J.items()}
PLATES = DATA.get('plates') or {}
SIDES = (('L', 1), ('R', -1))


def sidev(v, s):
    return V(v.x * s, v.y, v.z)


def each(name):
    """'wing_*' -> [('wing_L', 1), ('wing_R', -1)]; a centre name -> itself."""
    return [(name[:-1] + sd, s) for sd, s in SIDES] if name.endswith('*') else [(name, 0)]
