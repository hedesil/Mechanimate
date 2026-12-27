"""The shapes of the machine: a plain biped whose joints already work. Replace the armour; keep the balls and cups, or move them with the
joint table of mecha.json. Metres at authored_height, front towards -Y, left side (+X); `part` mirrors what ends in `_*`.

Shoulders, wrists, hips and ankles are a full ball on the parent and a concentric cup on the child, so no turn can open a gap; the armour covers them.
Elbows and knees bend around one axis: a drum on the parent, a saddle on the child, a wheel at both ends. The abdomen is one solid segment between
two sockets. Rounded armour comes from `form`, `dome` and `panel`, faceted armour from `loft` and `stack`: the drawing decides, piece by piece. A limb (upperarm, forearm,
hand, thigh, shin, foot) is written around its own joint, along -z; parts with `True` at the end are written where they stand."""
from mechaforge.kit import *

R = dict(spine=0.52, chest=0.46, neck=0.33, head=0.29, shoulder=0.38, arm=0.46, elbow=0.32, wrist=0.24, hip=0.60, knee=0.44, ankle=0.46)       # ball radii
G0 = -J['ankle'][2]                                                                  # the ground, seen from the ankle


def side(name, s):
    x, y, z = J[name]
    return x * s, y, z


# ==============================================================================================
# HEAD AND TORSO
# ==============================================================================================
P = Pal()
cup(P, J['head'], R['head'], (0, 0, 1), 76)
stack(P['frame'], [(14.58, 0, 0, 0.42, 0.50, 0.14), (14.95, 0, 0, 0.50, 0.60, 0.16)])
stack(P['shell'], [(14.80, 0, 0.04, 0.58, 0.70, 0.18), (15.35, 0, 0.04, 0.62, 0.76, 0.20), (15.82, 0, 0.10, 0.46, 0.56, 0.18), (16.0, 0, 0.14, 0.28, 0.36, 0.12)])
box(P['glow!'], -0.40, 0.40, -0.80, -0.55, 15.08, 15.22, 0.03)
part('Head', 'head', P, True)
P = Pal()
cup(P, J['neck'], R['neck'], (0, 0, 1), 72)
ball(P, J['head'], R['head'], (0, 0, -1), 0.34)
part('Neck', 'neck', P, True)

P = Pal()                                                                            # chest: a dark core that carries four joints, armour around it
cup(P, J['chest'], R['chest'], (0, 0, 1), 78)
stack(P['frame'], [(12.22, 0, 0, 0.62, 0.60, 0.18), (12.50, 0, 0, 0.85, 0.75, 0.20), (13.20, 0, 0, 0.80, 0.70, 0.20)])
ball(P, J['neck'], R['neck'], (0, 0, -1), 0.45)
for s in (-1, 1):
    ball(P, side('shoulder', s), R['shoulder'], (-s, 0, 0), 0.75)
part('Chest_Core', 'chest', P, True)
P = Pal()
form(P, 'shell~', [oval(11.86, 0, -0.02, 0.70, 0.74, 3, 20), oval(12.10, 0, -0.04, 0.92, 0.98, 3, 20), oval(12.60, 0, -0.06, 1.06, 1.12, 2.8, 20), oval(13.10, 0, -0.02, 0.94, 1.00, 2.8, 20), oval(13.34, 0, 0.02, 0.66, 0.72, 2.6, 20)], 3)
stack(P['accent'], [(12.45, 0, -1.10, 0.30, 0.14, 0.05), (12.95, 0, -1.02, 0.36, 0.14, 0.05)])
box(P['frame'], -0.55, 0.55, 0.85, 1.35, 12.35, 13.05, 0.12)
socket(P, J['chest'], R['chest'], -1, 0.30, 0.64, 0.62, 0.04)
part('Chest', 'chest', P, True)
P = Pal()                                                                            # abdomen
core(P, J['spine'], R['spine'], J['chest'], R['chest'], 1.0, 0.95, 3)
part('Waist', 'spine', P, True)
telescope('belly_*', 0.085, 0.5, 'metal', 'metal')
P = Pal()
socket(P, J['spine'], R['spine'], 1, 0.32, 0.74, 0.70, 0.04)
stack(P['frame'], [(8.95, 0, 0, 0.30, 0.40, 0.10), (9.40, 0, 0, 0.30, 0.50, 0.10), (10.12, 0, 0, 0.36, 0.36, 0.10)])
wrap(P, 'shell', [oval(9.84, 0, 0, 0.66, 0.72, 3, 20), oval(10.02, 0, 0, 0.96, 0.90, 3, 20), oval(10.22, 0, 0, 1.00, 0.92, 3, 20), oval(10.36, 0, 0, 0.92, 0.86, 3, 20)], 0.08)
for s in (-1, 1):
    box(P['frame'], *sorted((0.56 * s, 0.90 * s)), -0.40, 0.40, 9.90, 10.10, 0.05)
    lug(P, (0.34 * s, 0.70, 10.62), 0.12, 0.10, (0.34 * s, 0.60, 10.10))
box(P['accent'], -0.26, 0.26, -0.98, -0.70, 9.10, 10.05, 0.06)
box(P['frame'], -0.20, 0.20, -0.75, -0.30, 9.20, 9.60, 0.04)
for s in (-1, 1):
    ball(P, side('hip', s), R['hip'], (-0.8 * s, 0, 0.6), 0.95, segs=20)
part('Pelvis', 'pelvis', P, True)
joint('waist', 'pelvis', 'spine', R['spine'])
joint('chest', 'spine', 'chest', R['chest'])
joint('neck', 'chest', 'neck', R['neck'])
joint('head', 'neck', 'head', R['head'])

# ==============================================================================================
# ARMS
# ==============================================================================================
P = Pal()
cup(P, J['shoulder'], R['shoulder'], (1, 0, 0), 74)
ball(P, J['upperarm'], R['arm'], (-1, 0, 0), 0.72)
stack(P['frame'], [(13.05, 1.86, 0, 0.12, 0.20, 0.05), (13.62, 1.90, 0, 0.12, 0.20, 0.05)])
dome(P, 'shell', (2.42, 0, 13.10), 0.84, 0.80, 0.66, 0.08, low=0.05, power=2.6, turn=Ry(12), lining='frame')
part('Shoulder', 'shoulder_*', P, True)
P = Pal()
cup(P, (0, 0, 0), R['arm'], (0.45, 0, -0.89), 74)
stack(P['frame'], [(-0.46, 0.05, 0, 0.26, 0.28, 0.08), (-L_UARM + 0.55, 0, 0, 0.24, 0.26, 0.08)])
stack(P['shell'], [(-0.62, 0.05, 0, 0.36, 0.40, 0.12), (-0.80, 0.05, 0, 0.42, 0.46, 0.13), (-1.42, 0, 0, 0.36, 0.40, 0.12)])
loft(P['frame'], [octo(0, 0, 0.21, 0.18, 0.05, -L_UARM + 0.16), octo(0, 0, 0.24, 0.26, 0.07, -L_UARM + 0.56)])
barrel(P, (0, 0, -L_UARM), R['elbow'], 0.26, 'metal!', 3)
for s in (-1, 1):
    wheel(P, (0.24 * s, 0, -L_UARM), (s, 0, 0), 0.40, 0.14, 'frame~', 'metal!')
part('Upper_Arm', 'upperarm_*', P)
P = Pal()
saddle(P, (0, 0, 0), R['elbow'], 0.23, 62, 34, 0.11, 'frame')
stack(P['frame'], [(-0.38, 0, 0.03, 0.26, 0.26, 0.08), (-L_FARM + 0.36, 0, 0, 0.26, 0.26, 0.08)])
form(P, 'shell~', [oval(-1.64, 0, 0, 0.32, 0.36, 3), oval(-1.40, 0, 0, 0.40, 0.44, 3), oval(-0.82, 0, 0.02, 0.46, 0.50, 3), oval(-0.58, 0, 0.03, 0.36, 0.38, 3)], 3)
box(P['accent'], 0.36, 0.48, -0.24, 0.24, -1.35, -0.85, 0.04)
ball(P, (0, 0, -L_FARM), R['wrist'], (0, 0, 1), 0.40)
part('Forearm', 'forearm_*', P)
KN = V(*HAND.knuckles)
P = Pal()                                                                            # hand: palm inwards, one bone for the four fingers
cup(P, (0, 0, 0), R['wrist'], (0, 0, -1), 68, 0.08)
stack(P['frame'], [(-0.28, 0, 0, 0.16, 0.26, 0.06), (-0.52, 0.02, 0, 0.17, 0.40, 0.07)])
for y in (-0.44, 0.38):
    box(P['frame'], -0.10, 0.10, y, y + 0.06, KN.z - 0.10, -0.40, 0.02)
rod(P['metal!'], KN + V(0, -0.46, 0), KN + V(0, 0.46, 0), 0.07, 0.07, 10)
for a, b, w in (((0, -0.36, -0.40), (-0.06, -0.60, -0.70), 0.10), ((-0.06, -0.59, -0.66), (-0.16, -0.56, -0.98), 0.085)):
    rod(P['frame'], a, b, w, w * 0.8, 8)
part('Hand', 'hand_*', P)
P = Pal()
for i, k in enumerate((0.95, 1.05, 1.0, 0.85)):
    y = -0.27 + 0.18 * i
    lathe(P['frame!'], [(0.085, -0.08), (0.13, -0.08), (0.13, 0.08), (0.085, 0.08), (0.085, -0.08)], facing((0, y, 0), (0, 1, 0)), 10)
    stack(P['frame'], [(-0.80 * k, -0.13, y, 0.06, 0.06, 0.02), (-0.44 * k, 0.0, y, 0.085, 0.08, 0.02), (-0.10, 0, y, 0.09, 0.08, 0.02)])
part('Fingers', 'fingers_*', P)
joint('shoulder', 'chest', 'shoulder_*', R['shoulder'])
joint('upper arm', 'shoulder_*', 'upperarm_*', R['arm'])
joint('elbow', 'upperarm_*', 'forearm_*', R['elbow'])
joint('wrist', 'forearm_*', 'hand_*', R['wrist'])
joint('fingers', 'hand_*', 'fingers_*', 0)

# ==============================================================================================
# LEGS
# ==============================================================================================
P = Pal()
cup(P, (0, 0, 0), R['hip'], (0.25, 0, -0.97), 78, 0.12, segs=20)
stack(P['frame'], [(-0.62, 0.02, 0, 0.38, 0.40, 0.12), (-L_THIGH + 0.72, 0, 0, 0.32, 0.34, 0.10)])
stack(P['shell'], [(-0.86, 0.02, 0, 0.50, 0.54, 0.16), (-1.10, 0.02, 0, 0.58, 0.64, 0.18), (-2.50, 0, 0, 0.48, 0.52, 0.15), (-2.70, 0, 0, 0.40, 0.44, 0.13)])
loft(P['frame'], [octo(0, 0, 0.27, 0.24, 0.06, -L_THIGH + 0.24), octo(0, 0, 0.32, 0.36, 0.09, -L_THIGH + 0.76)])
barrel(P, (0, 0, -L_THIGH), R['knee'], 0.34, 'metal!', 3)
for s in (-1, 1):
    wheel(P, (0.32 * s, 0, -L_THIGH), (s, 0, 0), 0.54, 0.18, 'frame~', 'metal!')
part('Thigh', 'thigh_*', P)
P = Pal()                                                                            # the saddle goes far up in front and stays short behind, so the shin can fold back
saddle(P, (0, 0, 0), R['knee'], 0.31, 96, 18, 0.13, 'frame')
cap = [[(-0.20, -0.52, 0.44), (0, -0.62, 0.48), (0.20, -0.52, 0.44)], [(-0.34, -0.60, 0.0), (0, -0.80, 0.0), (0.34, -0.60, 0.0)], [(-0.26, -0.56, -0.60), (0, -0.70, -0.66), (0.26, -0.56, -0.60)]]
panel(P, Surface(cap, out=(0, -1, 0), ridges=(1,)), 'accent', 0.08, fine=(3, 3), lining='frame')
box(P['frame'], -0.16, 0.16, -0.62, -0.44, -0.40, -0.10, 0.04)
stack(P['frame'], [(-0.56, 0, -0.06, 0.34, 0.34, 0.10), (-L_SHIN + 0.50, 0, 0, 0.32, 0.34, 0.10)])
form(P, 'shell~', [oval(-3.64, 0, 0, 0.38, 0.42, 3), oval(-3.40, 0, 0, 0.44, 0.50, 3), oval(-2.20, 0, 0.06, 0.54, 0.64, 2.8), oval(-1.10, 0, 0.02, 0.54, 0.62, 2.8), oval(-0.78, 0, -0.06, 0.42, 0.46, 2.8)], 3)
cup(P, (0, 0, -L_SHIN), R['ankle'], (0, 0, 1), 74)
part('Shin', 'shin_*', P)
P = Pal()
ball(P, (0, 0, 0), R['ankle'], (0, 0, -1), 0.80)
stack(P['frame'], [(G0 + 0.12, 0, 0.0, 0.46, 0.60, 0.12), (G0 + 0.70, 0, 0.0, 0.38, 0.46, 0.12)])
box(P['frame'], -0.44, 0.44, TOE_J[1] + 0.12, -0.40, G0 + 0.14, G0 + 0.56, 0.05)
rod(P['metal!'], (-0.62, TOE_J[1], TOE_J[2]), (0.62, TOE_J[1], TOE_J[2]), 0.20, 0.20, 14)
stack(P['shell'], [(G0, 0, 0.66, 0.50, 0.44, 0.12), (G0 + 0.32, 0, 0.64, 0.50, 0.42, 0.12), (G0 + 0.58, 0, 0.56, 0.36, 0.28, 0.10)])
part('Foot', 'foot_*', P)
P = Pal()                                                                            # toes: written around the ankle, like the foot
for x0, x1 in ((-0.58, -0.04), (0.04, 0.58)):
    lathe(P['frame'], [(0.22, 0), (0.33, 0), (0.33, x1 - x0), (0.22, x1 - x0), (0.22, 0)], facing((x0, TOE_J[1], TOE_J[2]), (1, 0, 0)), 14)
    loft(P['shell'], [[V(x, y, G0 + z) for x, z in ((x0, 0), (x1, 0), (x1, h * 0.6), (x1 - 0.08, h), (x0 + 0.08, h), (x0, h * 0.6))] for y, h in ((TOE_J[1] - 0.24, 0.62), (-1.60, 0.56), (-2.35, 0.24))])
part('Toes', 'toe_*', P)
joint('hip', 'pelvis', 'thigh_*', R['hip'])
joint('knee', 'thigh_*', 'shin_*', R['knee'])
joint('ankle', 'shin_*', 'foot_*', R['ankle'])
joint('toes', 'foot_*', 'toe_*', 0)


# Parts on the back or anywhere else with bones of their own (`bones` in mecha.json) move through two optional functions. Both return
# {bone without _L: rotation of the left side}; the right side is mirrored.
#
# def back(flap, sweep, spread):            Idle and Walk: slow waves of about -4 to 4 degrees; + is tips outwards, backwards, open
#     return {'wing': Rx(0.4 * sweep) @ Ry(0.3 * flap)}
#
# def back_follow(yaw, flap):               turns, starts and stops: degrees that the part lags behind the body
#     return {'wing': Rz(yaw) @ Ry(0.3 * flap)}
