"""Bones, forward kinematics and the two-bone leg solver.

A pose is a `state`: st['pel'] world matrix of the pelvis, st['fk'][bone] rotation from the rest pose, st['feet'][side] where the ankle
stands (pos, yaw, kyaw = way the knee points, heel = lift about the toes, strike = toes up about the heel), st['root'] travel."""
from math import sqrt
import bpy
from . import contract
from .machine import *
from .mathkit import *

PARENT = {'root': None, 'pelvis': 'root', 'spine': 'pelvis', 'chest': 'spine', 'neck': 'chest', 'head': 'neck'}
OFFS = {}                          # fk bones: offset from the parent's origin, in rest axes
AIM = {'root': 'back', 'pelvis': 'up'}        # which way the displayed bone points
LEN = {'root': 1.5, 'pelvis': 1.0}


def fk(name, parent, joint, pjoint, aim='up', length=0.8):
    PARENT[name] = parent
    OFFS[name] = joint - pjoint
    AIM[name], LEN[name] = aim, length



for _b, _p, _n in (('spine', 'pelvis', 1.0), ('chest', 'spine', 1.6), ('neck', 'chest', 0.45), ('head', 'neck', 1.3)):
    fk(_b, _p, Jv[_b], Jv[_p], length=_n)
O = V(0, 0, 0)
for sd, s in SIDES:
    fk('shoulder_' + sd, 'chest', sidev(Jv['shoulder'], s), Jv['chest'], 'up', 1.0)
    fk('upperarm_' + sd, 'shoulder_' + sd, sidev(Jv['upperarm'], s), sidev(Jv['shoulder'], s), 'down', L_UARM)
    fk('forearm_' + sd, 'upperarm_' + sd, V(0, 0, -L_UARM * K), O, 'down', L_FARM)
    fk('hand_' + sd, 'forearm_' + sd, V(0, 0, -L_FARM * K), O, 'down', 0.7)
    fk('fingers_' + sd, 'hand_' + sd, sidev(V(*HAND.knuckles), s) * HS * K, O, 'down', 0.3)
    for n, (y, k) in FINGERS.items():         # fingers with three joints each; `fingers` turns them together
        for i in range(3):
            fk('%s%d_%s' % (n, i + 1, sd), 'fingers_' + sd if i == 0 else '%s%d_%s' % (n, i, sd),
               V(0, y, 0) * HS * K if i == 0 else V(0, 0, -HAND.phalanges[i - 1] * k * HS * K), O, 'down', HAND.phalanges[i] * k * HS)
    for i in range(3 if HAND.get('thumb') else 0):
        fk('thumb%d_%s' % (i + 1, sd), 'hand_' + sd if i == 0 else 'thumb%d_%s' % (i, sd),
           sidev(V(*HAND.thumb.at), s) * HS * K if i == 0 else V(0, 0, -HAND.thumb.lengths[i - 1] * HS * K), O, 'down', HAND.thumb.lengths[i] * HS)
    for b, p, n in (('thigh', 'pelvis', L_THIGH), ('shin', 'thigh', L_SHIN), ('foot', 'shin', 1.2), ('toe', 'foot', 1.6)):
        PARENT['%s_%s' % (b, sd)] = p if p == 'pelvis' else '%s_%s' % (p, sd)
        AIM['%s_%s' % (b, sd)], LEN['%s_%s' % (b, sd)] = ('fwd' if b == 'toe' else 'down'), n
for _b in BONES_EXTRA:                        # plates, back parts and anything else the machine adds
    for n, s in each(_b['name']):
        p = _b['parent'].replace('*', n[-1])
        if 'at' in _b:                        # a place in the rest pose; its parent must stand unturned there
            fk(n, p, sidev(V(*_b['at']), s or 1) * K, Jv[p], _b['aim'], _b['length'])
        else:
            fk(n, p, sidev(V(*_b['offset']), s or 1) * K, O, _b['aim'], _b['length'])
TRUNK = 'pelvis', 'spine', 'chest', 'neck', 'head', 'shoulder'      # their parts are written where they stand
PISTONS = []                       # (name, sleeve bone, rod bone, bone and point that hold the sleeve, bone and point that hold the rod)


def held_at(bone, p, s):
    """A point written as the parts of that bone are (trunk: where it stands; limbs: around their joint) -> from its origin."""
    v, kind = V(*p), bone[:-2] if bone[-2:] in ('_L', '_R') else bone
    if kind in TRUNK:
        v = v - V(*J[kind])
    return sidev(v, s) * K


for _n, _p in (DATA.get('pistons') or {}).items():
    for n, s in each(_n):                     # two bones that always look at each other; `solve` turns them
        s, sd = s or 1, n[-2:] if _n.endswith('*') else ''
        a, b = n[:len(n) - len(sd)] + '_sleeve' + sd, n[:len(n) - len(sd)] + '_rod' + sd
        pa, pb = _p['from'].replace('_*', sd), _p['to'].replace('_*', sd)
        PARENT[a], PARENT[b] = pa, pb
        AIM[a], AIM[b], LEN[a], LEN[b] = 'down', 'up', 0.5, 0.5
        PISTONS.append((n[:len(n) - len(sd)], a, b, pa, held_at(pa, _p['at'], s), pb, held_at(pb, _p['end'], s)))
WARN = set()


def arm_rot(sw=0, abd=0, tw=0, bend=0, ftw=0, hp=0, htw=0):
    """Arm in degrees: sw forwards, abd outwards, tw twist, bend elbow, ftw forearm twist, hp wrist, htw hand twist."""
    return dict(upperarm=Rx(-sw) @ Ry(-abd) @ Rz(tw), forearm=Rx(-bend) @ Rz(ftw), hand=Rx(-hp) @ Rz(HAND.turn + htw), fingers=I4)


def set_side(st, sd, rots):
    for b, m in rots.items():
        st['fk']['%s_%s' % (b, sd)] = m if sd == 'L' else SM @ m @ SM



def finger_rot(curl=None, thumb=(0, 0), spread=0):
    """curl: degrees at the three joints (or one number for a mitten hand), + closes. thumb: (across the palm, curl)."""
    curl = HAND.curl if curl is None else curl
    if not FINGERS:
        return dict(fingers=Ry(curl if isinstance(curl, (int, float)) else curl[0]))
    r = {}
    for n, (y, k) in FINGERS.items():
        for i in range(3):
            r['%s%d' % (n, i + 1)] = Rx(spread * y / 0.27 if i == 0 else 0) @ Ry(curl[i])
    if HAND.get('thumb'):
        r['thumb1'] = Rz(thumb[0]) @ Rx(-48) @ Ry(8)
        r['thumb2'], r['thumb3'] = Rx(14) @ Ry(thumb[1]), Rx(8) @ Ry(thumb[1])
    return r


def base():
    st = dict(pel=T(Jv['pelvis']), fk={}, feet={})
    for sd, s in SIDES:
        st['feet'][sd] = dict(pos=sidev(Jv['ankle'], s), yaw=FOOT_YAW, kyaw=KNEE_YAW, heel=0.0, pitch=0.0)
        set_side(st, sd, arm_rot(**ARM_REST))
        set_side(st, sd, finger_rot())
    return st



def solve(st):
    W = {'root': st.get('root', I4).copy(), 'pelvis': st['pel']}
    order = [b for b in OFFS if b not in W]
    while order:
        rest = []
        for b in order:
            p = PARENT[b]
            if p not in W:
                rest.append(b)
                continue
            W[b] = W[p] @ T(OFFS[b]) @ st['fk'].get(b, I4)
        order = rest
    l1, l2 = L_THIGH * K, L_SHIN * K
    for sd, s in SIDES:
        ft = st['feet'][sd]
        H = st['pel'] @ (sidev(Jv['hip'], s) - Jv['pelvis'])
        tj = V(*TOE_J) * K
        flat = T(ft['pos']) @ Rz(ft['yaw'] * s) @ Rx(ft['pitch'])
        if ft.get('strike'):                                # toe up, turning about the back edge of the heel
            hp = V(0, HEEL_Y, -J['ankle'][2]) * K
            flat = flat @ T(hp) @ Rx(-ft['strike']) @ T(-hp)
        F = flat @ T(tj) @ Rx(ft['heel']) @ T(-tj)          # heel lifts about the toe hinge, toe stays flat
        A = F.translation.copy()
        d = A - H
        D = d.length
        if D > l1 + l2 - 1e-3:
            WARN.add('leg %s overstretched by %.3f m' % (sd, D - l1 - l2))
        u = d / D
        pole = Rz(ft['kyaw'] * s) @ V(0, -BEND, 0)
        pole = (pole - u * pole.dot(u)).normalized()
        a = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
        h = sqrt(max(l1 * l1 - a * a, 0.0))
        Kn = H + u * a + pole * h
        for b, top, bot in (('thigh', H, Kn), ('shin', Kn, A)):
            z = (top - bot).normalized()
            y = -BEND * (pole - z * pole.dot(z)).normalized()       # both bones keep their front, whichever way the knee points
            W['%s_%s' % (b, sd)] = frame(top, y=y, z=z)
        W['foot_' + sd] = F
        W['toe_' + sd] = F @ T(tj) @ Rx(-ft['heel'] + ft.get('toe', 0.0))
    for _, a, b, pa, va, pb, vb in PISTONS:
        A, B = W[pa] @ va, W[pb] @ vb
        z = (A - B).normalized()
        y = W[pa].to_3x3() @ V(0, 1, 0)
        if abs(y.dot(z)) > 0.9:
            y = W[pa].to_3x3() @ V(0, 0, 1)
        y = (y - z * y.dot(z)).normalized()
        W[a], W[b] = frame(A, y=y, z=z), frame(B, y=y, z=z)
    return W



REST = solve(base())
if WARN:
    raise RuntimeError('rest pose: ' + '; '.join(sorted(WARN)))
BONES = []                         # parents first
_todo = list(PARENT)
while _todo:
    _next = [b for b in _todo if PARENT[b] is None or PARENT[b] in BONES]
    if not _next:
        raise RuntimeError('bones without a parent: ' + ', '.join(_todo))
    BONES += _next
    _todo = [b for b in _todo if b not in BONES]

# ---- the Blender armature ----
AIMS = dict(up=((1, 0, 0), (0, 0, 1), (0, -1, 0)), down=((1, 0, 0), (0, 0, -1), (0, 1, 0)), back=((1, 0, 0), (0, 1, 0), (0, 0, 1)), fwd=((-1, 0, 0), (0, -1, 0), (0, 0, 1)))
ORI = {k: Matrix([v[0], v[1], v[2]]).transposed().to_4x4() for k, v in AIMS.items()}
RIG = None
LOCREST = {}


def build_rig(collection):
    global RIG
    arm = bpy.data.armatures.new(contract.RIG)
    RIG = bpy.data.objects.new(contract.RIG, arm)
    collection.objects.link(RIG)
    bpy.context.view_layer.objects.active = RIG
    bpy.ops.object.mode_set(mode='EDIT')
    for b in BONES:
        eb = arm.edit_bones.new(b)
        eb.head, eb.tail = (0, 0, 0), (0, LEN[b] * K, 0)
        eb.matrix = REST[b] @ ORI[AIM[b]]
        eb.length = LEN[b] * K
        if PARENT[b]:
            eb.parent = arm.edit_bones[PARENT[b]]
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.display_type = 'STICK'
    RIG.show_in_front = True
    for b in BONES:
        bn = arm.bones[b]
        LOCREST[b] = bn.parent.matrix_local.inverted() @ bn.matrix_local if bn.parent else bn.matrix_local.copy()
        RIG.pose.bones[b].rotation_mode = 'QUATERNION'
    return RIG


def basis(W, b):
    c = ORI[AIM[b]]
    w = W[b] @ c
    return LOCREST[b].inverted() @ ((W[PARENT[b]] @ ORI[AIM[PARENT[b]]]).inverted() @ w if PARENT[b] else w)

