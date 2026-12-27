"""Numbers taken from the rig of the open file: contact of the feet, gaps, crossings, bends, pipes that end in the air."""
import json
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

LOW = 0.015                        # a sole point lower than this (m) is on the ground
BENDS = dict(forearm='upperarm', shin='thigh')            # measured as the bend between both limbs; all other bones as the turn from rest


class Rig:
    def __init__(s):
        s.rig = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
        s.parts, s.weights = {}, {}                       # name -> (bone, rest vertices in the world, faces); part -> bones that move it
        for o in bpy.context.scene.objects:
            if o.type != 'MESH' or not any(m.type == 'ARMATURE' for m in o.modifiers):
                continue
            me, mw = o.data, np.array(o.matrix_world)
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', co)
            use = [tuple((g.group, round(g.weight, 4)) for g in v.groups if g.weight > 1e-6) for v in me.vertices]
            kinds = set(use)
            s.weights[o.name] = sorted({o.vertex_groups[g].name for k in kinds for g, w in k}), all(len(k) == 1 and abs(k[0][1] - 1) < 1e-3 for k in kinds)
            bone = s.weights[o.name][0][0] if s.weights[o.name][0] else s.rig.data.bones[0].name
            s.parts[o.name] = (bone, co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3], [tuple(p.vertices) for p in me.polygons])
        s.inv = {b.name: b.matrix_local.inverted() for b in s.rig.data.bones}
        s.head = {b.name: np.append(np.array(b.head_local), 1.0) for b in s.rig.data.bones}
        s.parent = {b.name: b.parent.name if b.parent else None for b in s.rig.data.bones}
        s.sole = {}
        for b in ('foot_L', 'foot_R', 'toe_L', 'toe_R'):
            co = [p[1] for p in s.parts.values() if p[0] == b]
            co = np.concatenate(co) if co else np.zeros((1, 3))
            s.sole[b] = co[co[:, 2] < co[:, 2].min() + 0.6]
        s.joints = json.loads(s.rig['joints']) if 'joints' in s.rig else []
        s.pistons = json.loads(s.rig['pistons']) if 'pistons' in s.rig else []
        s.by = {}
        for n, p in s.parts.items():
            s.by.setdefault(p[0], []).append(n)

    def now(s):
        return {b.name: np.array(s.rig.matrix_world @ b.matrix @ s.inv[b.name]) for b in s.rig.pose.bones}

    def still(s, data):
        """A stored test pose: bone -> location, rotation."""
        s.rig.animation_data.action = None
        for pb in s.rig.pose.bones:
            pb.rotation_mode = 'QUATERNION'
            pb.location, pb.rotation_quaternion = data[pb.name]
        bpy.context.view_layer.update()
        return s.now()

    def pose(s, act, f):
        for pb in s.rig.pose.bones:
            pb.matrix_basis = Matrix()
        ad = s.rig.animation_data or s.rig.animation_data_create()
        if ad.action != act:
            ad.action = act
            ad.action_slot = act.slots[0]
        bpy.context.scene.frame_set(int(f), subframe=f - int(f))
        return s.now()

    def cross(s, M):
        """Triangle pairs that cut each other, for every two parts on different bones."""
        vs = s.vs = {n: co @ M[b][:3, :3].T + M[b][:3, 3] for n, (b, co, _) in s.parts.items()}
        box = {n: (v.min(0), v.max(0)) for n, v in vs.items()}
        tr = s.tr = {n: BVHTree.FromPolygons(v.tolist(), s.parts[n][2]) for n, v in vs.items()}
        out, ns = {}, sorted(vs)
        for i, a in enumerate(ns):
            for b in ns[i + 1:]:
                if s.parts[a][0] != s.parts[b][0] and (box[a][0] <= box[b][1]).all() and (box[b][0] <= box[a][1]).all():
                    k = len(tr[a].overlap(tr[b]))
                    if k:
                        out[a, b] = k
        return out

    def place(s, a, b):
        """After cross(): where a is cut by b, as a point of the rest pose; the middle of the triangles."""
        co, tris = s.parts[a][1], s.parts[a][2]
        t = sorted({i for i, _ in s.tr[a].overlap(s.tr[b])})
        return [round(float(x), 2) for x in np.mean([co[list(tris[i])].mean(0) for i in t], axis=0)] if t else None

    def gaps(s, M, near=60):
        """After cross(): joint -> (distance between both sides, how far the cup drifts from the ball)."""
        out = {}
        for name, pa, ch, r in s.joints:
            for sd in ('L', 'R') if '*' in pa + ch else ('',):
                a, b = pa.replace('*', sd), ch.replace('*', sd)
                key = (name + ' ' + sd).strip()
                if a not in s.by or b not in s.by:
                    out[key] = (9.0, 0.0)                    # one side has no mesh at all
                    continue
                c = (M[b] @ s.head[b])[:3]
                pts = np.concatenate([s.vs[n] for n in s.by[b]])
                pts = pts[np.argsort(np.linalg.norm(pts - c, axis=1))[:near]]
                g = min(s.tr[n].find_nearest(p)[3] for n in s.by[a] for p in pts.tolist())
                if g and any(s.tr[n].overlap(s.tr[m]) for n in s.by[a] for m in s.by[b]):
                    g = 0.0
                out[key] = (g, float(np.linalg.norm(c - (M[a] @ s.head[b])[:3])) if r else 0.0)
        return out

    def aimed(s, M):
        """Turn both halves of every piston to each other, as the game does after it mixes two poses."""
        out = dict(M)
        for name, a, b, *_ in s.pistons:
            for sd in ('L', 'R') if '*' in a else ('',):
                x, y = a.replace('*', sd), b.replace('*', sd)
                ends = {n: (M[n] @ s.head[n])[:3] for n in (x, y)}
                for n, o in ((x, y), (y, x)):
                    was, now = M[n][:3, :3] @ (s.head[o] - s.head[n])[:3], ends[o] - ends[n]
                    was, now = was / np.linalg.norm(was), now / np.linalg.norm(now)
                    c = np.cross(was, now)
                    k = np.array(((0, -c[2], c[1]), (c[2], 0, -c[0]), (-c[1], c[0], 0)))
                    R = np.eye(3) + k + k @ k / (1 + float(was @ now))
                    T = np.eye(4)
                    T[:3, :3], T[:3, 3] = R, ends[n] - R @ ends[n]
                    out[n] = T @ M[n]
        return out

    def travel(s, M):
        """piston -> how far (m) its rod leaves the sleeve or hits the end of it."""
        out = {}
        for name, a, b, sleeve, rod, rad in s.pistons:
            for sd in ('L', 'R') if '*' in a else ('',):
                x, y = a.replace('*', sd), b.replace('*', sd)
                d = float(np.linalg.norm((M[x] @ s.head[x] - M[y] @ s.head[y])[:3]))
                out[(name + ' ' + sd).strip()] = max(0.0, d - (sleeve + rod - rad), max(sleeve, rod) - d)
        return out

    def turned(s, M):
        """bone -> degrees: the bend of elbows and knees (0 = straight), the turn from the rest pose of the others."""
        out = {}
        for pb in s.rig.pose.bones:
            kind = pb.name[:-2] if pb.name[-2:] in ('_L', '_R') else pb.name
            if kind in BENDS:
                a, b = M[pb.name][:3, 2], M[BENDS[kind] + pb.name[-2:]][:3, 2]
                out[pb.name] = float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))
            elif kind not in ('root', 'pelvis'):
                q = pb.matrix_basis.to_quaternion()
                out[pb.name] = float(np.degrees(2 * np.arccos(min(1.0, abs(q.w)))))
        return out

    def lowest(s, M):
        """foot side -> height of its lowest sole point."""
        z = {b: float((co @ M[b][:3, :3].T + M[b][:3, 3])[:, 2].min()) for b, co in s.sole.items()}
        return {sd: min(z['foot_' + sd], z['toe_' + sd]) for sd in 'LR'}


def halfway(a, b):
    return {k: [[(x + y) / 2 for x, y in zip(a[k][0], b[k][0])], list(Quaternion(a[k][1]).slerp(Quaternion(b[k][1]), 0.5))] for k in a}


def wrong_knee(r, P):
    """How far (m) a knee is on the wrong side of the line from hip to ankle, seen along the foot. r.bend: 1 front, -1 back."""
    worst = 0.0
    for M in P:
        for sd in 'LR':
            hip, knee, ankle = ((M[b + sd] @ r.head[b + sd])[:3] for b in ('thigh_', 'shin_', 'foot_'))
            u = (ankle - hip) / np.linalg.norm(ankle - hip)
            out = (knee - hip) - u * ((knee - hip) @ u)
            ahead = M['foot_' + sd][:3, :3] @ np.array((0, -1.0, 0))
            worst = max(worst, float(-r.bend * (out @ ahead)))
    return worst


def contacts(r, P, drift=0.0):
    """Sliding (m) and twist (degrees) of the worst contact: the average of the sole points on the floor, followed from landing to lifting.
    P: poses in order. drift: metres per pose that the ground moves back (Walk runs on the spot)."""
    slide, twist = 0.0, 0.0
    for b, co in r.sole.items():
        prev, run, turn = None, None, 0.0
        for M in P:
            v = co @ M[b][:3, :3].T + M[b][:3, 3]
            down = v[:, 2] < LOW
            if prev is not None and (down & prev[1]).any():
                both = down & prev[1]
                if run is None:
                    run, turn = np.zeros(2), 0.0
                run = run + (v[both] - prev[0][both]).mean(0)[:2] - np.array((0, drift))
                R = M[b][:3, :3] @ prev[2][:3, :3].T
                turn += float(np.degrees(np.arctan2(R[1, 0] - R[0, 1], R[0, 0] + R[1, 1])))
                slide, twist = max(slide, float(np.linalg.norm(run))), max(twist, abs(turn))
            else:
                run = None
            prev = (v, down, M[b])
    return slide, twist


# ---- loose ends, in the rest pose ----
class Solid:
    """All the parts at rest as one tree of faces that knows which connected piece each face belongs to."""
    def __init__(s, r):
        s.owner, s.pieces = [], []                        # face -> piece; piece -> (part, bone)
        verts, faces = [], []
        for n, (bone, co, fs) in sorted(r.parts.items()):
            up = list(range(len(co)))

            def root(i):
                while up[i] != i:
                    up[i] = up[up[i]]
                    i = up[i]
                return i
            for f in fs:
                for a in f[1:]:
                    up[root(a)] = root(f[0])
            ids, at = {}, len(verts)
            for f in fs:
                k = root(f[0])
                if k not in ids:
                    ids[k] = len(s.pieces)
                    s.pieces.append((n, bone))
                s.owner.append(ids[k])
                faces.append(tuple(a + at for a in f))
            verts += co.tolist()
        s.verts, s.faces = verts, faces
        sides = {}
        for f, o in zip(faces, s.owner):
            for a, b in zip(f, f[1:] + f[:1]):
                e = o, min(a, b), max(a, b)
                sides[e] = sides.get(e, 0) + 1
        s.open = {e[0] for e, n in sides.items() if n % 2}   # pieces with holes have no inside
        s.tree = BVHTree.FromPolygons(verts, faces)

    def piece_at(s, p):
        return s.owner[s.tree.find_nearest(p)[2]]

    def inside(s, p, skip):
        """Is p within a closed piece that is not in skip? Counts the faces of each piece on the way out."""
        hits, o, d = {}, Vector(p), Vector((0.31, 0.22, 0.925)).normalized()
        for _ in range(400):
            h, n, i, dist = s.tree.ray_cast(o, d)
            if i is None:
                break
            hits[s.owner[i]] = hits.get(s.owner[i], 0) + 1
            o = h + d * 1e-4
        return any(k % 2 for w, k in hits.items() if w not in skip and w not in s.open)

    def held(s, p, r, skip, touch):
        """The pipe of radius r touches something else around p, or p is inside something."""
        return any(s.owner[i] != skip for _, _, i, _ in s.tree.find_nearest_range(p, r + touch)) or s.inside(p, (skip,))

    def hidden(s, p, d, r, skip):
        """Share of the directions around the end (d points outwards) that meet another surface nearby: 1 = the end is enclosed."""
        n = 0
        for i in range(48):                                # half a sphere around d
            z = (i + 0.5) / 48
            a, q = i * 2.399963, (1 - z * z) ** 0.5
            v = d.to_track_quat('Z', 'Y') @ Vector((np.cos(a) * q, np.sin(a) * q, z))
            o = Vector(p) + d * 0.002
            h = s.tree.ray_cast(o, v, 12 * r)
            n += h[2] is not None and s.owner[h[2]] != skip
        return n / 48


def loose_ends(r, solid, pipes, touch=0.02):
    """[(metres from the end of a pipe to the first place where something holds or hides it, part, end point, radius)], worst first."""
    out = []
    for part, pts, rad in pipes:
        pts = [Vector(p) for p in pts]
        if len(pts) < 2 or rad < 1e-4:
            continue
        me = solid.piece_at(pts[0] + (pts[1] - pts[0]) * 0.5 + (pts[1] - pts[0]).orthogonal().normalized() * rad)
        for line in (pts, pts[::-1]):
            d = (line[0] - line[1]).normalized()
            if solid.hidden(line[0], d, rad, me) >= 0.75:
                continue
            free, done = 0.0, False
            for a, b in zip(line, line[1:]):
                n = max(1, int((b - a).length / (rad * 0.5)))
                for i in range(n):
                    if solid.held(a.lerp(b, i / n), rad, me, touch):
                        done = True
                        break
                    free += (b - a).length / n
                if done:
                    break
            if free:
                out.append((free, part, [round(x, 2) for x in line[0]], rad))
    return sorted(out, key=lambda x: -x[0])


def floating(solid, touch):
    """Groups of pieces that no chain of contacts joins to the largest group: [(distance, parts, the closest other part, where)]."""
    up = list(range(len(solid.pieces)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for a, b in solid.tree.overlap(solid.tree):
        up[root(solid.owner[a])] = root(solid.owner[b])
    pts = {}
    for f, o in zip(solid.faces, solid.owner):
        pts.setdefault(o, set()).update(f)
    for o, vs in pts.items():                              # not only cuts: a corner of one close to a face of the other
        for v in vs:
            for _, _, i, _ in solid.tree.find_nearest_range(solid.verts[v], touch):
                up[root(solid.owner[i])] = root(o)
    groups = {}
    for o in pts:
        groups.setdefault(root(o), []).append(o)
    main, out = max(groups.values(), key=lambda g: sum(len(pts[o]) for o in g)), []
    for g in groups.values():
        if g is main or any(solid.inside(solid.verts[min(pts[o])], g) for o in g):
            continue
        rest = [i for i, o in enumerate(solid.owner) if o not in g]
        tree = BVHTree.FromPolygons(solid.verts, [solid.faces[i] for i in rest])
        d, i, v = min((h[3], h[2], v) for o in g for v in pts[o] for h in (tree.find_nearest(solid.verts[v]),))
        out.append((d, sorted({solid.pieces[o][0] for o in g}), solid.pieces[solid.owner[rest[i]]][0], [round(x, 2) for x in solid.verts[v]]))
    return out


# ---- parts of the same bone, in the rest pose ----
def bodies(co, faces):
    """The closed pieces of a part: [(tree, low corner, high corner)]. A piece with holes has no inside and is left out."""
    up = list(range(len(co)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for f in faces:
        for a in f[1:]:
            up[root(a)] = root(f[0])
    groups, out = {}, []
    for f in faces:
        groups.setdefault(root(f[0]), []).append(f)
    for fs in groups.values():
        sides = {}
        for f in fs:
            for a, b in zip(f, f[1:] + f[:1]):
                e = min(a, b), max(a, b)
                sides[e] = sides.get(e, 0) + 1
        if any(n % 2 for n in sides.values()):
            continue
        ids = {i: k for k, i in enumerate(sorted({i for f in fs for i in f}))}
        v = co[sorted(ids)]
        out.append((BVHTree.FromPolygons(v.tolist(), [[ids[i] for i in f] for f in fs]), v.min(0), v.max(0)))
    return out


def spread_points(co, faces, step):
    """Points all over a surface, about a step apart."""
    out = [co[list({i for f in faces for i in f})]]
    for f in faces:
        for a, b, c in ((co[f[0]], co[f[i]], co[f[i + 1]]) for i in range(1, len(f) - 1)):
            n = min(12, int(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / step))
            if n > 1:
                i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
                k = i + j <= n
                out.append(a + (b - a) * (i[k] / n)[:, None] + (c - a) * (j[k] / n)[:, None])
    return np.concatenate(out)


def depth(pts, solids):
    """How deep (m) the deepest of the points lies inside one of the solids, and where."""
    best = (0.0, None)
    way = Vector((0.31, 0.22, 0.925)).normalized()
    for tree, lo, hi in solids:
        for p in pts[((pts > lo) & (pts < hi)).all(1)].tolist():
            d = tree.find_nearest(p)[3]
            if d <= best[0]:
                continue
            o, n = Vector(p), 0
            for _ in range(200):
                h, _, i, _ = tree.ray_cast(o, way)
                if i is None:
                    break
                n += 1
                o = h + way * 1e-4
            if n % 2:
                best = (d, [round(x, 2) for x in p])
    return best


def buried(r, step=0.12):
    """Two parts of one bone that cut into each other: {(a, b): (metres, where)}. The smaller of both depths counts: a bracket or a neck that enters an
    armour plate is a mounting (the plate does not enter the bracket), two bodies that want the same place enter each other."""
    out, box = {}, {n: (p[1].min(0), p[1].max(0)) for n, p in r.parts.items()}
    pts, solid, tree = {}, {}, {}
    for bone, names in r.by.items():
        for i, a in enumerate(sorted(names)):
            for b in sorted(names)[i + 1:]:
                if not ((box[a][0] <= box[b][1]).all() and (box[b][0] <= box[a][1]).all()):
                    continue
                for n in (a, b):
                    if n not in pts:
                        co, fs = r.parts[n][1], r.parts[n][2]
                        pts[n], solid[n], tree[n] = spread_points(co, fs, step), bodies(co, fs), BVHTree.FromPolygons(co.tolist(), fs)
                if tree[a].overlap(tree[b]):
                    out[a, b] = min(depth(pts[a], solid[b]), depth(pts[b], solid[a]), key=lambda x: x[0])
    return out
