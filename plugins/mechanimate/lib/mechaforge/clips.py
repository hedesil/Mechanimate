"""The 14 clips, built frame by frame: feet planted in the world, legs solved, pelvis fitted to what both legs reach.
Lengths and phases come from contract.py and never change, distances from the stride of the machine; how a machine carries itself comes from `clips` in mecha.json.
Numbers written here are metres at authored_height and degrees, like those of mecha.json."""
from math import cos, exp, pi, radians, sin, sqrt
import bpy
import numpy as np
from . import contract, skeleton
from .contract import DUTY, START_END, TURN_WALK
from .poses import *

C = DATA.clips
POST, IDLE, GAIT, TURN, STOP, START = C.posture, C.idle, C.walk, C.turn, C.stop, C.start
IDLE_N, WALK_N = contract.IDLE_FRAMES, contract.WALK_FRAMES
# the stride of this machine, in the units of this file
CONTACT, CYCLE, START_LAG = STRIDE.contact / K, STRIDE.cycle / K, STRIDE.start_lag / K
STOP_SPEED, STOP_TIME = STRIDE.speed / K, contract.STOP_TIME
DROOP = GAIT.get('foot_droop', 0)             # degrees that the toes hang in the middle of a swing
LOOSE = GAIT.get('loose', 1.0)                 # how far each part of the body trails behind the one that carries it
GIVE = GAIT.get('give', 1.0)                   # how much trunk, shoulders and elbows sink after each landing
SURGE = GAIT.get('surge', 0.05)                # how much the pelvis falls behind its even travel at each landing
ROLL_BACK = GAIT.get('shoulder_roll', 5.0)     # degrees that spine and chest lean back over the standing leg
STEADY = GAIT.get('head_steady')               # share of the trunk's turn and roll that neck and head take back; missing: fixed angles
ARMS = {sd: dict(dict(shoulder_swing=4, elbow_swing=11, arm_back=0), **dict(GAIT, **GAIT.get('arm_' + sd, {}))) for sd, s in SIDES}
WALK_X, WALK_Y, WALK_YAW = GAIT.ankle_line, GAIT.foot_centre, GAIT.foot_yaw
BACK = {}                          # the functions `back` and `back_follow` of shape.py, if it has them


def posture(st):
    """How the machine holds itself on top of any movement. Idle and Walk carry it; the other clips blend them."""
    for b in ('spine', 'chest', 'neck', 'head'):
        st['fk'][b] = st['fk'].get(b, I4) @ Rx(POST[b])


def hand_life(st, sd, wave, amp=1.0):
    """Relaxed fingers: a little more curl towards the little finger. wave(lag) is -1..1; each finger answers a little later."""
    if not FINGERS:
        set_side(st, sd, finger_rot(HAND.curl[0] + 5 * wave(0.02) * amp))
        return
    out = finger_rot()
    for k, n in enumerate(FINGERS):
        w = wave(0.02 * k) * amp
        c = finger_rot(curl=(15 + 2.5 * k + 3.5 * w, 20 + 2.5 * k + 4.5 * w, 14 + 1.5 * k + 3.0 * w))
        out.update({b: m for b, m in c.items() if b.startswith(n)})
    if HAND.get('thumb'):
        out['thumb2'], out['thumb3'] = Rx(14) @ Ry(2 + 2 * wave(0.05) * amp), Rx(8) @ Ry(3 + 2 * wave(0.07) * amp)
    set_side(st, sd, out)


def back(st, flap=0.0, sweep=0.0, spread=0.0):
    """Back parts that live with Idle and Walk: about -4 to 4 each, + tips outwards, back, open."""
    if 'back' in BACK:
        for sd, s in SIDES:
            set_side(st, sd, BACK['back'](flap, sweep, spread))


def back_follow(st, sd, yaw, flap):
    """Back parts that lag behind the body in turns, starts and stops. yaw: degrees, seen on the left side."""
    if 'back_follow' in BACK:
        for b, m in BACK['back_follow'](yaw, flap).items():
            turn_side(st, b, sd, m)


def idle_state(f):
    t = 2 * pi * ((f - 1) % (IDLE_N - 1)) / (IDLE_N - 1)
    st = base()
    br = sin(t)
    st['pel'] = pel(IDLE.sway * sin(t - 0.6), 0, -IDLE.hip_drop + 0.020 * br, pitch=0.4 * br, roll=0.35 * sin(t - 0.6))
    st['fk']['spine'] = Rx(0.6 * sin(t - 0.4))
    st['fk']['chest'] = Rx(-1.1 * sin(t - 0.7)) @ Rz(0.8 * sin(t - 0.6))
    st['fk']['neck'] = Rx(0.7 * sin(t - 0.9))
    st['fk']['head'] = Rz(5.0 * sin(t - 1.2)) @ Rx(0.8 * sin(t - 1.0))
    for sd, s in SIDES:
        a = dict(ARM_REST)
        a['sw'] += 1.4 * sin(t - 0.9) - POST.arms
        a['abd'] += 0.9 * sin(t - 0.6)
        a['bend'] += 2.0 + 2.0 * sin(t - 1.2)
        r = arm_rot(**a)
        r['shoulder'] = Ry(-1.0 * sin(t - 0.6))
        set_side(st, sd, r)
        hand_life(st, sd, lambda lag, s=s: sin(t - 1.4 - 0.3 * s - 2 * pi * lag), 0.7)
    posture(st)
    back(st, flap=1.6 * sin(t - 0.8), sweep=1.5 * sin(t - 0.5), spread=2.0 * sin(t - 1.1))
    return st


BOB = None


def walk_bob():
    """Pelvis height over the Walk cycle: as high as both legs allow, highest over the standing leg, with a small sink after each landing."""
    global BOB
    n, top = 240, (L_THIGH + L_SHIN) * K * C.reach
    BOB, cap = np.zeros(n), np.zeros(n)
    for i in range(n):
        st = walk_state(1 + i / n * (WALK_N - 1), plain=True)
        W, c = solve(st), []
        for sd, s in SIDES:
            H, A = st['pel'] @ (sidev(Jv['hip'], s) - Jv['pelvis']), W['foot_' + sd].translation
            c.append(A.z + sqrt(max(top * top - (H.x - A.x) ** 2 - (H.y - A.y) ** 2, 1.0)) - H.z)
        cap[i] = min(c) / K
    WARN.clear()
    cap = np.minimum(cap, np.roll(cap, n // 2))
    u = np.arange(n) / n
    want = np.minimum(cap, GAIT.hip_top) - GAIT.sink * np.exp(2.6 * (np.cos(4 * pi * (u - 0.10)) - 1))
    d = np.minimum(np.arange(n), n - np.arange(n)) / n
    k = np.exp(-0.5 * (d / 0.035) ** 2)
    blur = lambda x: np.real(np.fft.ifft(np.fft.fft(x) * np.fft.fft(k / k.sum())))
    goal = want.copy()
    for _ in range(60):
        BOB = blur(goal)
        goal = goal - np.maximum(0, BOB - cap)
    BOB = BOB - max(0.0, (BOB - cap).max())
    print('WALK hips, metres from the rest height: %.3f to %.3f' % (BOB.min() * K, BOB.max() * K))


def walk_state(f, plain=False):
    u = ((f - 1) % (WALK_N - 1)) / (WALK_N - 1)          # left heel lands at u = 0, right heel at 0.5
    st = base()

    def step(lag, k=2.6):                                # 0..1 pulse twice per cycle: the body sinking after each landing
        return exp(k * (cos(4 * pi * (u - lag)) - 1))

    def side(lag=0.0):                                   # +1 over the left stance leg
        return cos(2 * pi * (u - DUTY / 2 - lag))

    def turn(lag=0.0):                                   # +1 when the left leg is in front
        return cos(2 * pi * (u - lag))

    dz = 0.0 if plain else float(np.interp(u * len(BOB), np.arange(len(BOB) + 1), np.append(BOB, BOB[0])))
    st['pel'] = pel(GAIT.side_shift * side(-0.02), -GAIT.hips_forward - SURGE * step(0.11), dz, pitch=GAIT.pitch + 0.8 * GIVE * step(0.09), roll=GAIT.roll * side(), yaw=-GAIT.hip_turn * turn())
    roll = 0.48 * ROLL_BACK * side(0.04 * LOOSE), 0.52 * ROLL_BACK * side(0.07 * LOOSE)
    yaw = GAIT.spine_turn * turn(0.03 * LOOSE), GAIT.chest_turn * turn(0.06 * LOOSE)
    st['fk']['spine'] = Rx(0.6 * GIVE * step(0.12)) @ Ry(roll[0]) @ Rz(yaw[0])
    st['fk']['chest'] = Rx(1.2 * GIVE * step(0.15)) @ Ry(roll[1]) @ Rz(yaw[1])
    if STEADY is None:
        back_yaw, back_roll = (4.0 * turn(0.06), 5.0 * turn(0.06)), (0.0, 0.0)
    else:                                                # what the shoulders do now is what neck and head undo
        y, x = STEADY * (sum(yaw) - GAIT.hip_turn * turn()), STEADY * (sum(roll) - GAIT.roll * side())
        back_yaw, back_roll = (0.45 * y, 0.55 * y), (0.45 * x, 0.55 * x)
    st['fk']['neck'] = Rx(-0.6 * GIVE * step(0.16)) @ Ry(-back_roll[0]) @ Rz(-back_yaw[0])
    st['fk']['head'] = Rx(-1.5 - 1.4 * GIVE * step(0.18)) @ Ry(-back_roll[1]) @ Rz(-back_yaw[1])
    posture(st)
    for sd, s in SIDES:
        p = (u if s > 0 else u + 0.5) % 1.0
        ft = st['feet'][sd]
        A = V(WALK_X * s, WALK_Y, J['ankle'][2])
        ft['yaw'], ft['kyaw'] = WALK_YAW, WALK_YAW * 0.8 * BEND
        if p < DUTY:
            q = p / DUTY
            y = -CONTACT / 2 + CONTACT * q
            z = 0.0
            ft['strike'] = GAIT.landing * (1 - ease(q / 0.15))
            ft['heel'] = GAIT.heel_lift * ease((q - 0.62) / 0.38) ** 1.3
        else:
            q = (p - DUTY) / (1 - DUTY)
            v = CONTACT / DUTY * (1 - DUTY)
            h00, h10, h01, h11 = 2 * q ** 3 - 3 * q * q + 1, q ** 3 - 2 * q * q + q, -2 * q ** 3 + 3 * q * q, q ** 3 - q * q
            y = h00 * CONTACT / 2 + h10 * v + h01 * -CONTACT / 2 + h11 * v
            z = GAIT.foot_lift * sin(pi * q) ** 2 * (1.25 - 0.5 * q)
            ft['heel'] = GAIT.heel_lift * (1 - ease(q / 0.55))
            ft['strike'] = GAIT.landing * ease((q - 0.45) / 0.55)
            ft['pitch'] = DROOP * sin(pi * q) ** 2
        ft['pos'] = (A + V(0, y, z)) * K
        arm = ARMS[sd]
        c = turn(0.03 * LOOSE) * s                        # +1 when this side's leg is forward
        late = turn(0.09 * LOOSE) * s                     # the forearm, then the hand, follow the upper arm
        a = arm_rot(sw=ARM_REST.sw - POST.arms - arm['arm_back'] - arm['arm_swing'] * c, abd=arm['arms_out'] - 4.5 * c + GIVE * step(0.16), tw=0,
                    bend=arm['elbow'] - arm['elbow_swing'] * late + 3 * GIVE * step(0.16), hp=3 * GIVE * step(0.20) - 5 * turn(0.13 * LOOSE) * s)
        a['shoulder'] = Rx(arm['shoulder_swing'] * turn(0.03) * s) @ Ry(1.2 * GIVE * step(0.13))
        set_side(st, sd, a)
        hand_life(st, sd, lambda lag, s=s: -turn(0.12 * LOOSE + lag) * s)
    back(st, flap=1.0 - 4.0 * step(0.18, 1.6), sweep=2.0 * cos(4 * pi * (u - 0.15)), spread=0.4 + 3.0 * step(0.21, 1.6))
    plates(st)
    for b, m in (('skirt_F', Rx(-1.8 * step(0.17))), ('skirt_B', Rx(1.8 * step(0.19)))):          # they swing out a little late
        if b in PLATES:
            st['fk'][b] = m @ st['fk'][b]
    return st


# ----------------------------------------------------------------------------------------------
# turns and stops: real steps over the ground. States are in world space; st['root'] is the travel and yaw the game must apply
# ----------------------------------------------------------------------------------------------
TURN_YAW = 45                      # degrees between the feet while they take turns
SIDEOF = dict(SIDES)
def turn_fk(st, bone, m):
    st['fk'][bone] = m @ st['fk'].get(bone, I4)


def turn_side(st, bone, sd, m):
    turn_fk(st, bone + '_' + sd, m if sd == 'L' else SM @ m @ SM)


def swing_foot(ft, t, t0, t1, lift, heel, strike=0.0, pre=0.18, late=0.6, way=jerk):
    """Heel peels off before t0, foot travels, lands at t1. Returns the share of the way."""
    if t < t0:
        ft['heel'] = max(ft.get('heel', 0.0), heel * ease((t - t0 + pre) / pre))
        return 0.0
    q = (t - t0) / (t1 - t0)
    if q < 1:
        ft['pos'] = ft['pos'] + V(0, 0, lift * sin(pi * min(1, q) ** 0.85) ** 2) * K
        ft['heel'] = heel * (1 - ease(q / late))
        ft['strike'] = strike * ease((q - 0.5) / 0.4)
    else:
        ft['strike'] = strike * (1 - ease((t - t1) / 0.12))
    return way(q ** 0.92 if q < 1 else 1)


def fit_legs(states):
    """Lower the pelvis just enough for both legs to reach their feet."""
    n, top = len(states), (L_THIGH + L_SHIN) * K * C.reach
    cap = np.zeros(n)
    for i, st in enumerate(states):
        W = solve(st)
        for sd, s in SIDES:
            H, A = st['pel'] @ (sidev(Jv['hip'], s) - Jv['pelvis']), W['foot_' + sd].translation
            h2 = (H.x - A.x) ** 2 + (H.y - A.y) ** 2
            cap[i] = min(cap[i], A.z + sqrt(max(top * top - h2, 1.0)) - H.z)
    low = np.array([cap[max(0, i - 2):i + 3].min() for i in range(n)])
    low = np.minimum(smooth(low, 0.055), cap)
    for i, st in enumerate(states):
        st['pel'] = T((0, 0, low[i])) @ st['pel']
    WARN.clear()
    return low


def turn_states(sign, deg):
    """Turn on the spot from Idle to Idle. sign +1 = to the left. The foot on that side opens first, then the feet take turns."""
    near, far = ('L', 'R') if sign > 0 else ('R', 'L')
    if deg == 90:
        n, steps = 55, [(near, 0.24, 0.72, 45), (far, 0.80, 1.40, 90), (near, 1.46, 1.90, 90)]
    else:
        n, steps = 99, [(near, 0.24, 0.74, 45), (far, 0.82, 1.42, 90), (near, 1.50, 2.12, 135), (far, 2.20, 2.82, 180), (near, 2.90, 3.36, 180)]
    end, last = (n - 1) / FPS, steps[-1][2]
    feet = {sd: [] for sd, s in SIDES}
    ang = {sd: np.zeros(n) for sd in feet}
    load = {sd: np.ones(n) for sd in feet}
    for i in range(n):
        t = i / FPS
        for sd, s in SIDES:
            mine = [q for q in steps if q[0] == sd]
            ft = dict(pos=V(0, 0, 0), heel=0.0, pitch=0.0, strike=0.0)
            a0, a = 0.0, 0.0
            for _, t0, t1, a1 in mine:
                if t < t1 + 0.2 or t1 == mine[-1][2]:
                    big = (a1 - a0) / 90
                    a = a0 + (a1 - a0) * swing_foot(ft, t, t0, t1, TURN.foot_lift + 0.40 * big, TURN.heel_lift, 4 if sd == far else 0)
                    pull = sin(pi * min(1, max(0, (t - t0) / (t1 - t0)))) ** 2 * 0.35 * big
                    load[sd][i] = 1 - (ease((t - t0 + 0.12) / 0.12) - ease((t - t1) / 0.14))
                    break
                a0 = a1
            ang[sd][i] = a
            p = Rz(sign * a) @ (sidev(Jv['ankle'], s) * 1.0)
            r = 1 - pull / 3.0
            ft['pos'] = V(p.x * r, p.y * r, p.z) + ft['pos']
            feet[sd].append(ft)
    lead = smooth((ang['L'] + ang['R']) / 2, 0.13)                                   # pelvis yaw
    k = int(0.07 * FPS + 0.5)
    lead = np.concatenate([lead[k:], np.full(k, lead[-1])])
    gate = curve(lambda t: jerk(t / 0.32) * jerk((end - t) / 0.42), n)               # everything below is exactly Idle at both ends
    lead = lead - lead[0] * (1 - curve(lambda t: ease(t / 0.3), n))
    lead = lead + (deg - lead[-1]) * curve(lambda t: ease((t - end + 0.3) / 0.3), n)
    root = curve(lambda t: deg * jerk((t - 0.05) / (last + 0.05)), n)
    body = spring(lead, 1.5, 0.62)
    arms = spring(body, 1.1, 0.42)
    fan = spring(body, 1.4, 0.35)
    look = np.concatenate([lead[7:], np.full(7, lead[-1])])
    sup = np.array([[sum(load[sd][i] * feet[sd][i]['pos'][c] for sd in feet) / sum(load[sd][i] for sd in feet) for i in range(n)] for c in (0, 1)])
    com = [sway(sup[c], 0.42) for c in (0, 1)]
    rate = np.gradient(lead) * FPS
    out = []
    for i in range(n):
        t, g = i / FPS, gate[i]
        x = t / end                                                                  # the idle breathing runs once, at its own speed at both ends
        ph = (x ** 3 - 2 * x * x + x) * (n - 1) + (3 * x * x - 2 * x ** 3) * (IDLE_N - 1) + (x ** 3 - x * x) * (n - 1)
        st = idle_state(1 + ph % (IDLE_N - 1))
        st['root'] = Rz(sign * root[i])
        st['free'] = g
        yaw = sign * lead[i]
        off = Rz(-yaw) @ V(com[0][i], com[1][i], 0)
        off.y -= J['ankle'][1] * K
        hit = sum(dip(t, q[2] - 0.02, 0.15) * (0.6 + 0.4 * (q[0] == far)) for q in steps)
        ready = jerk(t / 0.34) * (1 - jerk((t - last + 0.05) / (end - last)))
        dz = -TURN.hip_dip * ready - TURN.land_dip * hit * g
        tip = off.x / STRIDE.size                                                    # the same angles for a small machine
        lean = Ry(-1.9 * tip * g) @ Rx((1.0 * ready + 0.9 * hit) * g)
        st['pel'] = Rz(yaw) @ T((off.x * TURN.side_shift * g, off.y * 0.8 * g, dz * K)) @ st['pel'] @ lean
        lag = sign * (body[i] - lead[i]) * g
        turn_fk(st, 'spine', Rz(0.4 * lag) @ Ry(1.0 * tip * g) @ Rx(0.8 * hit * g))
        turn_fk(st, 'chest', Rz(0.6 * lag) @ Ry(1.2 * tip * g) @ Rx((0.4 * ready + 1.2 * dip(t - 0.05, last, 0.17)) * g))
        turn_fk(st, 'neck', Rx(-0.8 * ready * g))
        turn_fk(st, 'head', Rz(max(-24, min(24, 0.6 * sign * (look[i] - body[i]))) * g) @ Rx(-1.6 * hit * g))
        drag = sign * (arms[i] - body[i]) * g
        spin = rate[i] / 60 * g
        for sd, s in SIDES:
            ft = feet[sd][i]
            fy = sign * ang[sd][i]
            ft['yaw'] = FOOT_YAW + s * fy
            ft['kyaw'] = KNEE_YAW + s * (0.5 * fy + 0.5 * yaw)
            st['feet'][sd] = ft
            st['arm_' + sd] = dict(sw=-0.75 * drag * s, abd=(3.0 * spin + 4.5 * ready + 1.0 * hit) * g, bend=(7 * spin + 5 * ready + 2.5 * hit) * g)
            back_follow(st, sd, 0.35 * sign * (fan[i] - body[i]) * s * g, -2.2 * hit * g)
        out.append(st)
    return out


def stop_states(lead):
    """From Walk to Idle. The lead foot is leaving the ground at the first frame; it lands far ahead, then the other foot comes beside it."""
    s1 = 1 if lead == 'L' else -1
    n, u0 = contract.STOP_FRAMES, contract.STOP_PHASE[lead]
    end, D = (n - 1) / FPS, STOP_SPEED * STOP_TIME / 2
    land, lift2, land2 = 0.72, 0.92, 1.50
    go = curve(lambda t: STOP_SPEED * (t - STOP_TIME * ((t / STOP_TIME) ** 3 - 0.5 * (t / STOP_TIME) ** 4)) if t < STOP_TIME else D, n)
    acc = np.gradient(np.gradient(go)) * FPS * FPS
    acc[0] = acc[1] = 0
    push = -spring(acc, 1.3, 0.45)                                                   # what the torso feels, m/s2
    push2 = -spring(acc, 0.9, 0.40)
    start = walk_state(1 + u0 * (WALK_N - 1))
    out = []
    for i in range(n):
        t = i / FPS
        w = ease(t / 1.35)
        wk = walk_state(1 + (u0 + go[i] / CYCLE) * (WALK_N - 1))
        st = idle_state(1 + ((t - end) * FPS) % (IDLE_N - 1))
        gate = jerk(t / 0.35) * jerk((end - t) / 0.45)
        travel = V(0, -go[i], 0) * K
        st['root'] = T(travel)
        st['free'] = ease((end - t) / 0.4) * ease(t / 0.5)
        side = sin(pi * min(1, max(0, (t - 0.55) / 1.35))) ** 2                      # weight over the lead foot while the other one travels
        hit, hit2 = dip(t, land - 0.03, 0.22), dip(t, land2 - 0.03, 0.15)
        dz = -(STOP.hip_dip * hit + STOP.second_dip * hit2) * gate
        fwd = -0.17 * push[i] * gate                                                 # the hips sit back against the front leg, the torso leans over it
        st['pel'] = T(travel + V(STOP.side_shift * side * s1, -fwd, dz) * K) @ mixm(wk['pel'], st['pel'], w) @ Ry(-2.0 * side * s1) @ Rx((1.0 * push[i] + 1.2 * hit) * gate)
        for b in set(wk['fk']) | set(st['fk']):
            st['fk'][b] = mixm(wk['fk'].get(b, I4), st['fk'].get(b, I4), w)
        st['plates'] = ({b: m for b, m in wk['fk'].items() if b in PLATE_BONES}, ease(t / 0.5))
        turn_fk(st, 'spine', Ry(1.0 * side * s1) @ Rx(0.4 * push[i] * gate))
        turn_fk(st, 'chest', Ry(1.2 * side * s1) @ Rx((1.0 * push2[i] + 1.0 * hit2) * gate))
        turn_fk(st, 'neck', Rx(-0.6 * push[i] * gate))
        turn_fk(st, 'head', Rx(-1.2 * push2[i] * gate))
        for sd, s in SIDES:
            f0 = start['feet'][sd]
            t0, t1 = (0.0, land) if sd == lead else (lift2, land2)
            goal = sidev(Jv['ankle'], s) + V(0, -D, 0) * K
            ft = dict(pos=V(0, 0, 0), heel=0.0, pitch=0.0, strike=0.0)
            q = swing_foot(ft, t, t0, t1, STOP.foot_lift if sd == lead else STOP.second_lift, f0['heel'] if sd == lead else STOP.heel_lift, STOP.landing if sd == lead else 3, late=0.85 if sd == lead else 0.7, way=ease if sd == lead else jerk)
            ft['pos'] = f0['pos'].lerp(goal, q) + ft['pos']
            if sd == lead:                                                           # the step grows out of the Walk step, so its speed matches
                m, wf = ease(t / 0.4), wk['feet'][sd]
                ft['pos'] = (wf['pos'] + travel).lerp(ft['pos'], m)
                for k in ('heel', 'strike', 'pitch'):
                    ft[k] = wf[k] + (ft[k] - wf[k]) * m
            ft['yaw'] = WALK_YAW + (FOOT_YAW - WALK_YAW) * q
            ft['kyaw'] = wk['feet'][sd]['kyaw'] + (KNEE_YAW - WALK_YAW * 0.8 * BEND) * q
            st['feet'][sd] = ft
            st['arm_' + sd] = dict(sw=2.2 * push2[i] * gate, abd=(2.0 * hit + 1.0 * hit2 + 4.0 * side) * gate, bend=(2.2 * push2[i] + 3 * hit) * gate)
            back_follow(st, sd, -1.2 * push2[i] * gate, (-3.5 * hit - 2.0 * hit2) * gate)
        out.append(st)
    return out


START_LIFT, START_LAND, START_LIFT2 = 0.30, 0.78, 0.94    # seconds: first foot up, first foot down, other foot up
def start_states(lead, place=None):
    """From Idle to Walk at the speed of the stride. The lead foot takes a short step, the other one swings straight into the Walk cycle.
    place: (position, yaw, knee yaw) of the lead foot at the start, when it is not in the Idle stance."""
    s1 = 1 if lead == 'L' else -1
    n, half = contract.START_FRAMES, 0.0 if lead == 'L' else 0.5
    end, D = (n - 1) / FPS, (START_END[lead] - half) * CYCLE - START_LAG
    full = 2 * (end - D / STOP_SPEED)                                                # seconds to full speed, so that the travel fits the end pose
    late = max(0.0, end - full)
    go = curve(lambda t: STOP_SPEED * (full * ((t / full) ** 3 - 0.5 * (t / full) ** 4) if t < full else t - full / 2), n)
    acc = np.gradient(np.gradient(go)) * FPS * FPS
    acc[0] = acc[1] = 0
    acc[-1] = acc[-2] = 0
    drag = spring(acc, 1.2, 0.5)
    out = []
    for i in range(n):
        t = i / FPS
        w = ease((t - 0.22) / 1.05)
        u = half + (go[i] + START_LAG) / CYCLE
        wk, st = walk_state(1 + u * (WALK_N - 1)), idle_state(1 + i)
        travel = V(0, -go[i], 0) * K
        st['root'] = T(travel)
        st['free'] = ease(t / 0.4) * ease((end - t) / 0.4)
        gate = jerk((end - t) / 0.5)
        onto = jerk(t / 0.44) * (1 - ease((t - 0.58) / 0.74))                         # weight over the standing foot
        lean = jerk(t / 0.44) * (1 - ease((t - 0.75) / 0.85))                         # falls into the step before the foot leaves
        hit = dip(t, START_LAND - 0.03, 0.17) * gate
        dz = -START.hip_dip * jerk(t / 0.40) * (1 - ease((t - 0.55) / 0.5)) - START.land_dip * hit
        st['pel'] = T(travel + V(-START.side_shift * onto * s1, -START.lean * lean, dz) * K) @ mixm(st['pel'], wk['pel'], w) @ Ry(1.8 * onto * s1) @ Rx(2.4 * lean + 0.8 * hit)
        for b in set(wk['fk']) | set(st['fk']):
            st['fk'][b] = mixm(st['fk'].get(b, I4), wk['fk'].get(b, I4), w)
        st['plates'] = ({b: m for b, m in wk['fk'].items() if b in PLATE_BONES}, ease((end - t) / 0.5))
        turn_fk(st, 'spine', Ry(-1.2 * onto * s1) @ Rx(1.0 * lean))
        turn_fk(st, 'chest', Ry(-1.4 * onto * s1) @ Rx((1.2 * lean + 1.2 * dip(t, START_LAND, 0.18)) * gate))
        turn_fk(st, 'neck', Rx(-1.6 * lean))
        turn_fk(st, 'head', Rx((-2.0 * lean - 0.8 * hit) * gate))
        for sd, s in SIDES:
            f0, wf = st['feet'][sd], wk['feet'][sd]
            f0 = dict(pos=sidev(Jv['ankle'], s), yaw=FOOT_YAW, kyaw=KNEE_YAW)
            land = wf['pos'] + travel
            ft = dict(pos=V(0, 0, 0), heel=0.0, pitch=0.0, strike=0.0)
            if sd == lead:
                if place:
                    f0 = dict(zip(('pos', 'yaw', 'kyaw'), place))
                q = swing_foot(ft, t, START_LIFT, START_LAND, START.foot_lift, START.heel_lift, START.landing, late=0.7)
                if t >= START_LAND:                                                  # from here on it is the Walk foot
                    ft['heel'] = wf['heel']
                    ft['pos'] = land
                else:                                                                # where the Walk foot will stand
                    goal = V(land.x, (-CONTACT / 2 + START_LAG + WALK_Y) * K, J['ankle'][2] * K)
                    ft['pos'] = f0['pos'].lerp(goal, q) + ft['pos']
            else:
                q = ease((t - START_LIFT2) / 0.56)
                r = min(1, max(0, (t - START_LIFT2) / 0.50))
                ft['pos'] = f0['pos'].lerp(land, q) + V(0, 0, START.second_lift * sin(pi * r ** 0.8) ** 2) * K
                ft['heel'] = (1 - q) * 11 * ease((t - START_LIFT2 + 0.28) / 0.28) + q * wf['heel'] + 8 * sin(pi * r) ** 2
                ft['strike'], ft['pitch'] = q * wf['strike'], q * wf['pitch']
            ft['yaw'] = f0['yaw'] + (wf['yaw'] - f0['yaw']) * q
            ft['kyaw'] = f0['kyaw'] + (wf['kyaw'] - f0['kyaw']) * q
            if sd != lead:                                                           # the knee turns over the toes as the heel rises
                ft['kyaw'] += 10 * BEND * (1 - q) * ease((t - START_LIFT2 + 0.34) / 0.30)
            st['feet'][sd] = ft
            st['arm_' + sd] = dict(sw=-1.3 * drag[i] * gate, abd=(2.0 * onto + 1.0 * hit) * gate, bend=(1.6 * drag[i] + 3.0 * lean) * gate)
            back_follow(st, sd, 0.7 * drag[i] * gate, -2.2 * hit)
        out.append(st)
    return out


def turn_walk_states(sign, deg):
    """The turn clip until the other foot has landed; its last step becomes the first step of a start in the new direction."""
    near, far = ('L', 'R') if sign > 0 else ('R', 'L')
    i0 = TURN_WALK[deg]
    turn = turn_states(sign, deg)
    s, a = SIDEOF[near], sign * deg
    f0 = turn[i0]['feet'][near]
    back = Rz(-a)
    go = start_states(near, (back @ f0['pos'], f0['yaw'] - s * a, KNEE_YAW - s * sign * 22))
    out = turn[:i0]
    for i, st in enumerate(go):
        t, k = i / FPS, i0 + i
        old = turn[min(k, len(turn) - 1)]
        w = ease(t / 0.42)
        wp = ease(t / 0.70)                                                          # the pelvis waits for the foot
        fwd = Rz(a) @ st['root'].translation
        st['pel'] = mixm(T(fwd) @ old['pel'], Rz(a) @ st['pel'], wp)
        st['root'] = T(fwd) @ old['root']
        for b in set(old['fk']) | set(st['fk']):
            st['fk'][b] = mixm(old['fk'].get(b, I4), st['fk'].get(b, I4), w)
        st['free'] = old['free'] + (min(1, st['free'] if t > 0.4 else 1) - old['free']) * w
        for sd, s in SIDES:
            ft = st['feet'][sd]
            ft['pos'], ft['yaw'], ft['kyaw'] = Rz(a) @ ft['pos'], ft['yaw'] + s * a, ft['kyaw'] + s * a
            of = old['feet'][sd]
            if sd == far and t < 0.5:
                heel = ft['heel']
                st['feet'][sd] = ft = dict(of, heel=max(heel, of['heel']))
            if t < 1.0:                                                              # the knee follows the pelvis in the turn
                ft['kyaw'] = of['kyaw'] + (ft['kyaw'] - of['kyaw']) * w
            x, y = old['arm_' + sd], st['arm_' + sd]
            st['arm_' + sd] = {b: x[b] + (y[b] - x[b]) * w for b in x}
        out.append(st)
    return out


PLATE_BONES = {b for n in PLATES for b, s in each(n)}


def finish(states):
    """Fit the pelvis height, then plates and arms, which depend on the legs."""
    fit_legs(states)
    for st in states:
        for b in [b for b in st['fk'] if b in PLATE_BONES]:
            del st['fk'][b]
        out = plates(st)
        for b in [b for b in st['fk'] if b in PLATE_BONES]:
            st['fk'][b] = mixm(I4, st['fk'][b], st['free'])
        if 'plates' in st:
            wk, w = st['plates']
            for b, m in wk.items():
                st['fk'][b] = mixm(m, st['fk'].get(b, I4), w)
        for sd, s in SIDES:
            a = st['arm_' + sd]
            lift = a['abd'] + 0.7 * max(0.0, out[sd]) * st['free']
            b = 'upperarm_' + sd
            m = Rx(-a['sw']) @ Ry(-lift)
            st['fk'][b] = (m if s > 0 else SM @ m @ SM) @ st['fk'][b]
            m = Rx(-a['bend'])
            st['fk']['forearm_' + sd] = (m if s > 0 else SM @ m @ SM) @ st['fk']['forearm_' + sd]
    return states


def moves():
    """name -> list of states, one per frame."""
    out = {'Turn_%s%d' % (sd, a): turn_states(s, a) for a in (90, 180) for sd, s in SIDES}
    out.update({'Stop_' + sd: stop_states(sd) for sd, s in SIDES})
    out.update({'Start_' + sd: start_states(sd) for sd, s in SIDES})
    out.update({'TurnWalk_%s%d' % (sd, a): turn_walk_states(s, a) for a in (90, 180) for sd, s in SIDES})
    return {k: finish(v) for k, v in out.items()}


MOVES, CLIPS = {}, []


def prepare(hooks):
    """Work out every frame. hooks: the functions of shape.py."""
    BACK.update({k: hooks[k] for k in ('back', 'back_follow') if k in hooks})
    walk_bob()
    MOVES.update(moves())
    CLIPS[:] = [('Idle', idle_state, IDLE_N), ('Walk', walk_state, WALK_N)] + [(k, lambda f, v=v: v[f - 1], len(v)) for k, v in MOVES.items()]


def build_clips():
    rig = skeleton.RIG
    ad = rig.animation_data_create()
    acts = {}
    for name, fn, n in CLIPS:
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        ad.action = act
        prev = {}
        for f in range(1, n + 1):
            st = fn(f)
            W = solve(st)
            for b in BONES:
                if b == 'root' and 'root' not in st:             # Idle and Walk run on the spot
                    continue
                m = basis(W, b)
                q = m.to_quaternion()
                if b in prev and prev[b].dot(q) < 0:
                    q.negate()
                prev[b] = q
                pb = rig.pose.bones[b]
                pb.rotation_quaternion = q
                pb.keyframe_insert('rotation_quaternion', frame=f, group=b)
                if b in ('root', 'pelvis'):
                    pb.location = m.to_translation()
                    pb.keyframe_insert('location', frame=f, group=b)
        for fc in act.layers[0].strips[0].channelbags[0].fcurves:    # straight lines between frames, as in the .glb: curves pushed planted feet around between keys
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
        acts[name] = act
    if WARN:
        worst = {w.rsplit(' by ', 1)[0]: w for w in sorted(WARN, key=lambda w: float(w.split()[-2]))}
        raise RuntimeError('a foot cannot reach its place in %d cases, the worst: %s. Lower clips.reach, clips.walk.hip_top or the steps' % (len(WARN), '; '.join(worst.values())))
    return acts


def move_info():
    """For the check: clip, frame and frames per frame that each move starts from and ends on."""
    per = STOP_SPEED / CYCLE * (WALK_N - 1) / FPS
    at = lambda u: 1 + u * (WALK_N - 1)
    out = {}
    for k in MOVES:
        out[k] = dict(start=['Walk', at(contract.STOP_PHASE[k[-1]]), per] if k.startswith('Stop') else ['Idle', 1, 1], end=['Idle', IDLE_N, 1])
        if k.startswith(('Start', 'TurnWalk')):
            out[k]['end'] = ['Walk', at(START_END[k.split('_')[1][0]]), per]
        if k.startswith('TurnWalk'):
            out[k]['same'] = ['Turn' + k[8:], TURN_WALK[int(k[10:])]]
    return out
