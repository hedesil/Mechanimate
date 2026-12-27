"""Test poses, written as data in mecha.json, and the plates that give way to the legs."""
from math import atan2, degrees, hypot, radians, sin, cos
from .skeleton import *

HAND_POSES = dict(five=dict(open=dict(curl=(-4, 2, 2), thumb=(12, -4), spread=13), fist=dict(curl=(80, 88, 52), thumb=(-34, 34)), grip=dict(curl=(48, 52, 34), thumb=(-15, 20))),
                  mitten=dict(open=dict(curl=-15), fist=dict(curl=55), grip=dict(curl=40)))
NEEDED = ('step', 'crouch', 'raised', 'twist', 'wide', 'hands')          # every machine is tested in these


def pel(dx=0.0, dy=0.0, dz=0.0, pitch=0.0, roll=0.0, yaw=0.0):
    return T(Jv['pelvis'] + V(dx, dy, dz) * K) @ Rz(yaw) @ Ry(-roll) @ Rx(pitch)


_d = REST['thigh_L'].to_3x3() @ V(0, 0, -1)
REST_FWD, REST_OUT = degrees(atan2(-_d.y, -_d.z)), degrees(atan2(_d.x, -_d.z))


def plates(st):
    """Hip and waist plates open as far as the thighs need, without jumps. `plates` in mecha.json says how each one moves:
    front, back, out: on a pin, `gain` degrees for each degree of the thigh past `from`;  ball: turns with the thigh, `share` of the way.
    Returns the outward angle of each thigh."""
    W = solve(st)
    inv, fw, ou, dirs, high = W['pelvis'].to_3x3().inverted(), {}, {}, {}, {}
    for sd, s in SIDES:
        d = inv @ (W['thigh_' + sd].to_3x3() @ V(0, 0, -1))
        up = degrees(atan2(-d.y, hypot(d.x, d.z))) - REST_FWD
        high[sd] = ease((up - 45) / 20)                               # a thigh lifted this far moves the plates by its own direction, past the horizontal too
        fw[sd] = up if not high[sd] else degrees(atan2(-d.y, hypot(d.x, d.z) * (1 - high[sd]) - d.z * high[sd])) - REST_FWD
        ou[sd] = degrees(atan2(d.x * s, max(-d.z, 0.35))) - REST_OUT
        o = radians(REST_OUT + over(ou[sd], 0, 2.0))                  # a thigh that goes inwards does not pull its plate along
        f = radians(REST_FWD + fw[sd])
        dirs[sd] = V(sin(o) * cos(f), -sin(f), -cos(o) * cos(f))
        if high[sd]:
            dirs[sd] = dirs[sd].lerp(V(max(d.x * s, dirs[sd].x), d.y, d.z), high[sd]).normalized()
    for name, p in PLATES.items():
        for bone, s in each(name):
            sd = bone[-1]
            front, back = (fw[sd], -fw[sd]) if s else (max(fw.values()), -min(fw.values()))
            way = p['with']
            if way == 'ball':
                q = I4.to_quaternion().slerp(_d.rotation_difference(dirs[sd]), p.share).to_matrix().to_4x4()
                m = Ry(-4 * min(1, fw[sd] ** 2 / 400)) @ q
            elif way == 'front':
                m = Rx(-p.gain * over(front, p['from']))
            elif way == 'back':
                m = Rx(p.gain * over(back, p['from']))
            elif way == 'out':
                m = Ry(-p.gain * over(ou[sd], p['from']))
            else:
                raise ValueError('plates.%s: with must be front, back, out or ball' % name)
            st['fk'][bone] = SM @ m @ SM if s < 0 else m
    return ou


def turns(steps):
    """[["x", 20], [[0, 0.3, 0.9], 5]] -> one rotation after the other, in degrees."""
    m = I4.copy()
    for axis, a in steps:
        m = m @ (dict(x=Rx, y=Ry, z=Rz)[axis](a) if isinstance(axis, str) else Matrix.Rotation(radians(a), 4, V(*axis)))
    return m


def pose(name):
    st = base()
    if name == 'rest':
        return st
    p = DATA.poses[name]
    st['pel'] = pel(**p.get('pelvis', {}))
    for sd, s in SIDES:
        f = dict(p.get('feet', {}).get(sd, {}))
        if 'kyaw' in f:
            f['kyaw'] *= BEND
        if f:
            x, y, z = f.pop('at')
            st['feet'][sd].update(pos=V(x * s, y, J['ankle'][2] + z) * K, **f)
        a = dict(ARM_REST, **p.get('arms', {}).get(sd, {}))
        sh, hand = a.pop('shoulder', (0, 0)), a.pop('hand', None)
        r = arm_rot(**a)
        r['shoulder'] = Rx(-sh[0]) @ Ry(-sh[1])
        r.update(finger_rot(**(HAND_POSES['five' if FINGERS else 'mitten'][hand] if isinstance(hand, str) else hand or {})))
        set_side(st, sd, r)
    for bone, steps in p.get('turn', {}).items():
        for b, s in each(bone):
            m = turns(steps)
            st['fk'][b] = SM @ m @ SM if s < 0 else m
    plates(st)
    return st


def bone_data(st):
    """Location and rotation of every bone, as the .blend stores the test poses."""
    W = solve(st)
    return {b: [[round(v, 6) for v in m.to_translation()], [round(v, 6) for v in m.to_quaternion()]] for b in BONES for m in (basis(W, b),)}
