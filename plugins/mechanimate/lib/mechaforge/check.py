"""All the checks. forge.py runs the tasks side by side and joins their results: static, poses, glb, and one per group of clips.

Every result is a line: what was checked, where, the value, its limit, whether it passes and a message that names the cause."""
import json
import os
import bpy
import numpy as np
from . import contract, measure
from .measure import Rig, Solid, contacts, floating, halfway, loose_ends
from .state import Folder

LIMITS = {                         # name -> (limit, unit); 'max' unless said otherwise
    'joint gap': (0.03, 'm'), 'joint drift': (0.002, 'm'), 'crossing': (12, 'triangle pairs more than at rest'), 'crossing at rest': (0, 'triangle pairs between parts that no joint links'),
    'same bone': (0.05, 'm that two parts of one bone enter each other'), 'piston': (0.0, 'm outside the travel of the rod'),
    'loose end': (3.0, 'radii of the pipe without support'), 'floating piece': (0.03, 'm from the rest of the machine'), 'height': (0.05, 'm from the height of mecha.json'), 'sole height': (0.02, 'm from the floor'),
    'heel': (0.05, 'm from foot.heel of mecha.json'), 'foot sliding': (0.05, 'm per contact'), 'foot twist': (2.0, 'degrees per contact'), 'foot under floor': (0.02, 'm'),
    'loop error': (0.001, 'm'), 'clip start': (0.01, 'm from the clip before'), 'clip end': (0.01, 'm from the clip after'), 'speed jump': (0.6, 'm/s where two clips meet'),
    'pop': (13.0, 'm/s from one frame to the next'), 'travel': (0.02, 'm from the contract'), 'turn': (0.5, 'degrees from the contract'), 'length': (0, 'frames from the contract'),
    'walk phase': (0.05, 'of a cycle from the contract'), 'knee side': (0.002, 'm'), 'after import': (0.002, 'm'), 'joint limit': (None, 'degrees'),
}
TASKS = ['static', 'poses', 'glb', 'Walk', 'Idle,Stop_L', 'Stop_R,Start_L', 'Start_R,Turn_L90', 'Turn_R90,TurnWalk_L90', 'Turn_L180,TurnWalk_R90', 'Turn_R180', 'TurnWalk_L180', 'TurnWalk_R180']


class Results(list):
    def add(self, check, where, value, message, at='', limit=None):
        limit = LIMITS[check][0] if limit is None else limit
        self.append(dict(check=check, where=where, value=round(float(value), 5), limit=limit, unit=LIMITS[check][1], ok=bool(value <= limit), at=str(at), message=message))

    def rule(self, check, where, ok, message):
        """Something that is either right or wrong."""
        self.append(dict(check=check, where=where, value=bool(ok), limit=True, unit='', ok=bool(ok), at='', message=message))


def kind(bone):
    return bone[:-2] if bone[-2:] in ('_L', '_R') else bone


def limits(out, folder, r, M, at):
    table = folder.data['limits']
    for b, a in r.turned(M).items():
        if kind(b) in table:
            out.add('joint limit', b, a, '%s turns %.0f degrees in %s; limits.%s allows %s' % (b, a, at, kind(b), table[kind(b)]), at, table[kind(b)])


def neighbours(r, a, b):
    """Parts whose bones meet in a joint: their surfaces rub, so a few triangles may cross."""
    x, y = r.parts[a][0], r.parts[b][0]
    linked = {frozenset(n.replace('*', s) for n in j[1:3]) for j in r.joints + r.pistons for s in 'LR'}
    return x == y or frozenset((x, y)) in linked or r.parent[x] == y or r.parent[y] == x


def moving(out, r, M, base, at):
    """Gaps and crossings of one pose."""
    for (a, b), k in r.cross(M).items():
        over = k - base.get((a, b), 0)
        if over > 0:
            out.add('crossing', a + ' x ' + b, over, '%s cuts into %s: %d triangle pairs more than at rest, in %s, near %s of the rest pose' % (a, b, over, at, r.place(a, b)), at, None if neighbours(r, a, b) else 0)
    for j, (g, d) in r.gaps(M).items():
        out.add('joint gap', j, g, 'the joint "%s" opens %.3f m in %s' % (j, g, at), at)
        out.add('joint drift', j, d, 'both sides of the joint "%s" have centres %.3f m apart in %s' % (j, d, at), at)


    for j, v in r.travel(M).items():
        out.add('piston', j, v, 'the rod of the piston "%s" leaves its sleeve or hits its end by %.3f m in %s' % (j, v, at), at)


def same_bone(out, folder, r):
    """Parts of one bone never move against each other, so nothing else notices when one stands inside another. Intended ones are declared in `overlaps`."""
    small, told = min(1.0, folder.data['height'] / 15), [(set(o['parts']), o) for o in folder.data.get('overlaps', [])]
    plain = lambda n: n[:-2] if n[-2:] in ('_L', '_R') else n
    out.add('same bone', 'all parts', 0, '')
    for (a, b), (d, at) in measure.buried(r, 0.12 * small).items():
        out.add('same bone', a + ' + ' + b, d, '%s and %s, both on the bone %s, cut %.2f m into each other at %s. Move one of them, or declare it in `overlaps` of mecha.json with the reason' % (a, b, r.parts[a][0], d, at), at)
        for parts, o in told:
            if not out[-1]['ok'] and parts in ({a, b}, {plain(a), plain(b)}):
                if not o.get('reason') or 'up_to' not in o:
                    raise RuntimeError('mecha.json, overlaps: %s needs up_to (metres) and a reason' % sorted(parts))
                if d <= o['up_to']:
                    out[-1].update(ok=True, accepted=o['reason'])


def static(folder, r):
    out, d = Results(), folder.data
    for n, (bones, one) in r.weights.items():
        out.rule('one bone per part', n, one and len(bones) == 1, 'the part %s follows %s; every part must follow exactly one bone with full weight' % (n, ', '.join(bones) or 'no bone'))
    skeleton(out, r)
    for b in ('head', 'chest', 'pelvis', 'thigh_L', 'shin_L', 'foot_L', 'toe_L', 'thigh_R', 'shin_R', 'foot_R', 'toe_R'):
        out.rule('bone has a part', b, b in r.by, 'no part is on the bone ' + b)
    for b in set(map(kind, contract.PARENTS)) - {'root', 'pelvis', 'fingers'}:
        out.rule('limit is given', b, b in d['limits'], 'mecha.json has no limits.' + b)
    crown = [v for n, (b, v, f) in r.parts.items() if n == d['crown']]
    out.rule('crown', d['crown'], crown, 'no part is called %s, the crown of mecha.json' % d['crown'])
    if crown:
        top = float(crown[0][:, 2].max())
        out.add('height', d['crown'], abs(top - d['height']), 'the top of %s is at %.2f m, but the height of mecha.json is %.2f' % (d['crown'], top, d['height']))
    size(out, r)
    k = d['height'] / d['authored_height']
    for s in 'LR':
        co = r.sole['foot_' + s]
        ang = np.radians(d['foot']['yaw'])                 # the foot stands turned outwards
        edge = co[co[:, 2] < 0.02] - r.head['foot_' + s][:3]
        back = float((edge[:, 1] * np.cos(ang) + edge[:, 0] * np.sin(ang) * (-1 if s == 'L' else 1)).max()) if len(edge) else 9.0
        out.add('heel', 'foot_' + s, abs(back - d['foot']['heel'] * k), 'the sole of foot_%s ends %.2f m behind the ankle, but foot.heel says %.2f' % (s, back / k, d['foot']['heel']))
    solid = Solid(r)
    pipes = json.loads(r.rig['pipes']) if 'pipes' in r.rig else []
    out.add('loose end', 'all %d pipes' % len(pipes), 0, '')
    for m, part, at, rad in loose_ends(r, solid, pipes):
        out.add('loose end', part, m / rad, 'a pipe of %s ends in the air at %s: its last %.2f m (radius %.2f) touch nothing' % (part, at, m, rad), at)
    out.add('floating piece', 'all %d pieces' % len(solid.pieces), 0, '')
    for m, names, other, at in floating(solid, LIMITS['floating piece'][0]):
        out.add('floating piece', names[0], m, '%s touches nothing: the closest part, %s, is %.3f m away at %s' % (', '.join(names[:3]) + (' and %d more' % (len(names) - 3) if names[3:] else ''), other, m, at), at)
    for o in out:                                            # a defect that the owner accepts, with its size and the reason
        for a in d.get('accepted', []):
            if not o['ok'] and a['check'] in ('loose end', 'floating piece') and (a['check'], a['where']) == (o['check'], o['where']) and o['value'] <= a['up_to']:
                o.update(ok=True, accepted=a['reason'])
    same_bone(out, folder, r)
    base = r.cross({b: np.eye(4) for b in r.inv})
    for (a, b), n in base.items():
        if not neighbours(r, a, b):
            out.add('crossing at rest', a + ' x ' + b, n, '%s and %s cut each other in the rest pose near %s' % (a, b, r.place(a, b)))
    if not any(o['check'] == 'crossing at rest' for o in out):
        out.add('crossing at rest', 'all parts', 0, '')
    return out


def skeleton(out, r):
    for b, p in contract.PARENTS.items():
        out.rule('bone', b, r.parent.get(b, '-') == p, 'the bone %s is missing or its parent is not %s' % (b, p))


def size(out, r, where=''):
    """Soles on the floor, front towards -Y, left side at +X (in the .glb: front +Z, left +X, Y up)."""
    low = min(float(p[1][:, 2].min()) for p in r.parts.values())
    out.add('sole height', where or 'whole machine', abs(low), 'the lowest point is at %.3f m; the soles must stand at 0' % low)
    h = r.head
    if all(b in h for b in contract.PARENTS):
        front = all(h['toe_' + s][1] < h['foot_' + s][1] for s in 'LR')
        out.rule('faces the front', where or 'whole machine', front, 'the toes do not point to the front (-Y in Blender, +Z in the .glb)')
        out.rule('left is left', where or 'whole machine', h['foot_L'][0] > 0 > h['foot_R'][0], 'the bones of the left side (_L) must be at +X')
        out.rule('stands upright', where or 'whole machine', h['head'][2] > h['pelvis'][2] > h['foot_L'][2] > 0, 'head, hips and ankles are not one above the other (Z up in Blender, Y up in the .glb)')


def test_poses(folder, r):
    out = Results()
    poses = json.loads(r.rig['poses'])
    from_table = [n for n in ('step', 'crouch', 'raised', 'twist', 'wide', 'hands') if n not in poses]
    out.rule('test poses', 'mecha.json', not from_table, 'poses are missing: ' + ', '.join(from_table))
    base = r.cross(r.still(poses['rest']))
    for n, d in poses.items():
        for at, data in ((n, d),) if n == 'rest' else ((n + ' half', halfway(poses['rest'], d)), (n, d)):
            M = r.still(data)
            if 'half' in at and r.pistons:
                M = r.aimed(M)                                 # the game aims them again after every mix
            moving(out, r, M, base, 'the pose ' + at)
            if 'half' not in at:
                limits(out, folder, r, M, 'the pose ' + at)
                low = min(r.lowest(M).values())
                out.add('foot under floor', 'pose ' + at, max(0, -low), 'a foot is %.3f m under the floor in the pose %s' % (-low, at))
    return out


def relative(M):
    i = np.linalg.inv(M['root'])
    return {b: i @ m for b, m in M.items()}


CORNERS = [np.array(o) for o in ((0, 0, 0, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0))]


def far(r, D):
    """Largest movement in a set of matrix differences, at the bones and one metre along each axis; and the bone."""
    return max((max(float(np.linalg.norm((d @ (r.head[b] + o))[:3])) for o in CORNERS), b) for b, d in D.items())


def minus(A, B):
    return {b: A[b] - B[b] for b in A}


def clips(folder, r, names):
    out, moves, fps, info = Results(), json.loads(r.rig['moves']), contract.FPS, {}
    base = r.cross({b: np.eye(4) for b in r.inv})
    for name in names:
        want, act = contract.CLIPS[name], bpy.data.actions.get(name)
        if act is None:                                        # reported by the task `glb`
            continue
        f0, f1 = (int(round(v)) for v in act.frame_range)
        half = [r.pose(act, f / 2) for f in range(2 * f0, 2 * f1 + 1)]
        F = half[::2]
        feet(out, r, name, half, '')
        for i, M in enumerate(F):
            low = min(r.lowest(M).values())
            out.add('foot under floor', name, max(0, -low), 'a foot is %.3f m under the floor in %s, frame %d' % (-low, name, f0 + i), 'frame %d' % (f0 + i))
        for f in range(f0, f1 + 1):
            M = r.pose(act, f)
            limits(out, folder, r, M, '%s, frame %d' % (name, f))
            if (f - f0) % (12 if name == 'Idle' else 3) == 0:
                moving(out, r, M, base, '%s, frame %d' % (name, f))
        P = [relative(M) for M in F]
        rough = 0.0
        for i in range(1, len(P) - 1):
            v, b = far(r, {b: P[i + 1][b] - 2 * P[i][b] + P[i - 1][b] for b in P[0]})
            rough = max(rough, v * fps)
            out.add('pop', name, v * fps, '%s changes its speed by %.1f m/s in one frame, in %s, frame %d' % (b, v * fps, name, f0 + i), 'frame %d, %s' % (f0 + i, b))
        if name in moves:
            m = moves[name]
            for end, i, j, sign in (('start', 0, 1, 1), ('end', -1, -2, -1)):
                clip, at, step = m[end]
                other = bpy.data.actions[clip]
                q, q2 = relative(r.pose(other, at)), relative(r.pose(other, at + step * sign))
                e, b = far(r, minus(P[i], q))
                out.add('clip ' + end, name, e, '%s does not %s on %s: %s is %.3f m away' % (name, end, clip, b, e))
                v, b = far(r, minus(minus(P[j], P[i]), minus(q2, q)))
                out.add('speed jump', '%s, %s' % (name, end), v * fps, '%s jumps %.2f m/s between %s and %s' % (b, v * fps, clip, name), b)
            if 'same' in m:
                o = bpy.data.actions[m['same'][0]]
                e = max(far(r, minus(P[f - 1], relative(r.pose(o, f))))[0] for f in range(1, m['same'][1] + 1))
                out.add('clip start', name + ' = ' + m['same'][0], e, '%s differs from %s before they part' % (name, m['same'][0]), limit=2 * LIMITS['clip start'][0])
        else:
            e, b = far(r, minus(P[0], P[-1]))
            out.add('loop error', name, e, '%s does not loop: %s ends %.3f m from its start' % (name, b, e))
            v, b = far(r, minus(minus(P[1], P[0]), minus(P[-1], P[-2])))
            seam = max(LIMITS['speed jump'][0], rough)          # Walk lands a foot exactly there: not rougher than its other landing
            out.add('speed jump', name + ', loop', v * fps, '%s jumps %.2f m/s where %s starts again, more than anywhere else in the clip' % (b, v * fps, name), b, limit=round(seam, 2))
        info[name] = posture(r, F, want)
    return out, info


def feet(out, r, name, half, where):
    """half: poses every half frame."""
    drift = r.stride.cycle / (len(half) - 1) if name == 'Walk' else 0.0
    slide, twist = contacts(r, half, drift)
    label = name + where
    out.add('foot sliding', label, slide, 'a planted foot slides %.3f m in %s' % (slide, label))
    wrong = measure.wrong_knee(r, half)
    out.add('knee side', label, wrong, 'a knee bends %.3f m to the wrong side in %s; mecha.json says it points to the %s' % (wrong, label, 'front' if r.bend > 0 else 'back'))
    out.add('foot twist', label, twist, 'a planted foot turns %.1f degrees on the floor in %s' % (twist, label))


def posture(r, F, want):
    """Numbers to judge the carriage by; they have no limit."""
    lean = lambda b: [float(np.degrees(np.arcsin(np.clip(M[b][2, 1], -1, 1)))) for M in F]
    leg = lambda M, s: [np.array((M[b + s] @ r.head[b + s])[:3]) for b in ('thigh_', 'shin_', 'foot_')]
    full = sum(np.linalg.norm(np.diff([r.head[b][:3] for b in ('thigh_L', 'shin_L', 'foot_L')], axis=0), axis=1))
    rest = [full - np.linalg.norm(x[0] - x[2]) for M in F for x in (leg(M, 'L'), leg(M, 'R'))]
    reach = [max(float(np.hypot(*((co @ M[b][:3, :3].T + M[b][:3, 3])[:, :2] - M['root'][:2, 3]).T).max()) for b, co in r.sole.items()) for M in F]
    mean = lambda x: round(float(np.mean(x)), 2)
    return dict(pelvis_lean=mean(lean('pelvis')), chest_lean=mean(lean('chest')), head_lean=mean(lean('head')), hips_m=mean([(M['pelvis'] @ r.head['thigh_L'])[2] / 2 + (M['pelvis'] @ r.head['thigh_R'])[2] / 2 for M in F]),
                leg_reserve_m=round(float(min(rest)), 3), feet_reach_m=[mean(reach), round(max(reach), 2)])


def swings(r, poses):
    """[(side, first pose in the air, first pose on the ground again)] in order."""
    out, since, up = [], {}, measure.LOW * 4 / 3
    for i, M in enumerate(poses):
        for s, z in r.lowest(M).items():
            if z >= up:
                since.setdefault(s, i)
            elif s in since:
                a = since.pop(s)
                if i - a > 4:                                    # half frames
                    out.append((s, a, i))
    return sorted(out + [(s, a, len(poses)) for s, a in since.items()], key=lambda x: x[1])


def glb(folder, r):
    """The file that the game gets: import the draft again and compare it with the .blend, then measure the clips in it."""
    out = Results()
    acts = {a.name: a for a in bpy.data.actions}
    sample = {n: {f: r.pose(acts[n], f) for f in range(1, int(acts[n].frame_range[1]) + 1, 8)} for n in contract.CLIPS if n in acts}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = contract.FPS
    bpy.ops.import_scene.gltf(filepath=folder.draft)
    g = Rig()
    g.stride, g.bend = r.stride, r.bend
    out.rule('after import', 'node path', g.rig.name == contract.RIG and g.rig.data.bones[0].name == 'root', 'the .glb must have the path ' + contract.NODE_PATH)
    out.rule('after import', 'bones', g.parent == r.parent, 'bones or hierarchy change when the .glb is imported')
    out.rule('after import', 'parts', set(g.parts) == set(r.parts), 'parts change when the .glb is imported: %s' % sorted(set(g.parts) ^ set(r.parts))[:5])
    n1, n2 = (sum(len(f) - 2 for p in x.parts.values() for f in p[2]) for x in (r, g))
    out.rule('after import', 'triangles', n1 == n2, 'the .blend has %d triangles, the .glb %d' % (n1, n2))
    for n in set(g.parts) & set(r.parts):
        e = max(np.abs(g.parts[n][1].min(0) - r.parts[n][1].min(0)).max(), np.abs(g.parts[n][1].max(0) - r.parts[n][1].max(0)).max())
        out.add('after import', 'size of the parts', e, '%s has another size or place in the .glb' % n, n)
    e = max(float(np.linalg.norm(g.head[b] - r.head[b])) for b in r.head if b in g.head)
    out.add('after import', 'places of the bones', e, 'bones move %.3f m when the .glb is imported' % e)
    size(out, g, 'in the .glb')
    tracks = g.rig.animation_data.nla_tracks if g.rig.animation_data else []
    got = {t.name: t.strips[0].action for t in tracks}
    for t in tracks:
        t.mute = True
    for name, want in contract.CLIPS.items():
        out.rule('clip', name, name in got, 'the clip %s is missing' % name)
        if name not in got:
            continue
        act = got[name]
        f0, f1 = (int(round(v)) for v in act.frame_range)
        out.add('length', name, abs(f1 - f0 + 1 - want['frames']), '%s has %d frames; the contract says %d' % (name, f1 - f0 + 1, want['frames']))
        half = [g.pose(act, k / 2) for k in range(2 * f0, 2 * f1 + 1)]
        feet(out, g, name, half, ' (.glb)')
        for f, M in sample.get(name, {}).items():
            if 2 * (f - 1) < len(half):
                e, b = far(r, minus({b: half[2 * (f - 1)][b] for b in M}, M))
                out.add('after import', 'pose of ' + name, e, '%s is %.3f m from its place in the .blend, in %s, frame %d' % (b, e, name, f), 'frame %d' % f)
        w = np.linalg.inv(half[0]['root']) @ half[-1]['root']
        yaw = float(np.degrees(np.arctan2(w[1, 0], w[0, 0])))
        miss = (yaw - want['yaw'] + 180) % 360 - 180
        out.add('turn', name, abs(miss), '%s turns %.1f degrees; the contract says %d' % (name, yaw, want['yaw']))
        a = np.radians(want['yaw'])
        go = g.stride.travel(name)
        ahead, side = float(w[0, 3] * np.sin(a) - w[1, 3] * np.cos(a)), float(w[0, 3] * np.cos(a) + w[1, 3] * np.sin(a))
        out.add('travel', name, float(np.hypot(ahead - go, side)), '%s travels %.3f m ahead and %.3f to the side; the contract says %.3f and 0' % (name, ahead, side, go))
        sw = swings(g, half)
        if want['lead']:
            out.rule('leading foot', name, bool(sw) and sw[0][0] == want['lead'], 'in %s the first foot in the air must be %s' % (name, want['lead']))
        if name == 'Walk':
            for s, down in (('L', 0.0), ('R', 0.5)):
                mine = [(a / (len(half) - 1), b / (len(half) - 1)) for q, a, b in sw if q == s]
                up, land = (mine[0][0], mine[-1][1]) if s == 'L' and mine else mine[0] if mine else (9, 9)
                for what, v, w_ in (('lands', land, down), ('lifts', up, (down + contract.DUTY) % 1)):
                    e = abs((v - w_ + 0.5) % 1 - 0.5) if mine else 1.0
                    out.add('walk phase', '%s %s' % (s, what), e, 'in Walk the foot %s %s at %.2f of the cycle; the contract says %.2f' % (s, what, v, w_))
    return out


def main(args):
    """args: task, file for the result"""
    folder = Folder(os.environ['MECHA_DIR'])
    bpy.ops.wm.open_mainfile(filepath=folder.blend, load_ui=False)
    r, info = Rig(), {}
    r.stride, r.bend = contract.stride(folder.data), -1 if folder.data.get('knee') == 'back' else 1
    small = min(1.0, folder.data['height'] / 15)             # the limits in metres are for machines of 15 m and more; for a small one they are as much stricter
    for k, (v, unit) in LIMITS.items():
        if unit.split() and unit.split()[0] in ('m', 'm/s'):
            LIMITS[k] = v * small, unit
    measure.LOW *= small
    if args[0] == 'static':
        out = static(folder, r)
    elif args[0] == 'poses':
        out = test_poses(folder, r)
    elif args[0] == 'glb':
        out = glb(folder, r)
    else:
        out, info = clips(folder, r, args[0].split(','))
    worst = {}                                               # one line per thing: its worst moment
    for o in out:
        k = o['check'], o['where']
        if k not in worst or (not o['ok'], o['value']) > (not worst[k]['ok'], worst[k]['value']):
            worst[k] = o
    with open(args[1], 'w', encoding='utf-8') as f:
        json.dump(dict(checks=list(worst.values()), clips=info), f)
