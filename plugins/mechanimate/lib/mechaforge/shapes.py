"""Shape helpers: they add geometry to a bmesh and know nothing about the machine.
`loft` and `lathe` are adapted from AnyMachine (MIT, Copyright (c) 2026 Apekshik Panigrahi, full notice in LICENSE-THIRD-PARTY)."""
from math import cos, pi, radians, sin
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from .mathkit import *


def face(bm, vs):
    vs2 = []
    for v in vs:
        if v not in vs2:
            vs2.append(v)
    if len(vs2) < 3:
        return None
    try:
        return bm.faces.new(vs2)
    except ValueError:
        return None



def loft(bm, rings, cap0=True, cap1=True):
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(vr[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            face(bm, [a[i], a[j], b[j], b[i]])
    if cap0:
        face(bm, list(reversed(vr[0])))
    if cap1:
        face(bm, vr[-1])
    return vr



def lathe(bm, prof, M, segs=18):
    """Profile [(r, h), ...] revolved about M's z axis; r = 0 closes the solid."""
    rows = []
    for r, h in prof:
        if r < 1e-6:
            rows.append([bm.verts.new(M @ V(0, 0, h))] * segs)
        else:
            rows.append([bm.verts.new(M @ V(r * cos(2 * pi * i / segs), r * sin(2 * pi * i / segs), h)) for i in range(segs)])
    for a, b in zip(rows, rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            face(bm, [a[i], a[j], b[j], b[i]])
    return rows


def mark_pipe(bm, rings):
    """Number the rings of a pipe, so that the check can look for ends that stop in the air."""
    lay = bm.verts.layers.int.get('pipe')                 # only the bmeshes of a Pal have it
    if lay is None:
        return
    for i, ring in enumerate(rings):
        for v in ring:
            v[lay] = i + 1



def inset(pts, d):
    """Offset a counter-clockwise polygon inwards."""
    out = []
    n = len(pts)
    for i in range(n):
        p, a, b = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        e0, e1 = (p - a).normalized(), (b - p).normalized()
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
        m = (n0 + n1)
        if m.length < 1e-6:
            m = n0
        m.normalize()
        out.append(p + m * d / max(0.45, m.dot(n0)))
    return out



def plate(bm, pts, M, th, cham=0.05, bend=None):
    """Chamfered plate from a counter-clockwise 2D outline in M's xy plane, thickness along M's z. bend(u, v) -> extra z."""
    pts = [Vector(p) for p in pts]
    if sum(p.x * q.y - p.y * q.x for p, q in zip(pts, pts[1:] + pts[:1])) < 0:
        pts.reverse()
    bend = bend or (lambda u, v: 0.0)
    ins = inset(pts, cham)
    loft(bm, [[M @ V(p.x, p.y, w + bend(p.x, p.y)) for p in r] for r, w in ((pts, 0.0), (pts, th - cham * 0.8), (ins, th))])



def octo(cx, cy, hx, hy, ch, z):
    """Chamfered rectangle ring."""
    return [V(cx + x, cy + y, z) for x, y in ((hx, -hy + ch), (hx, hy - ch), (hx - ch, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy + ch), (-hx + ch, -hy), (hx - ch, -hy))]



def rod(bm, a, b, r0, r1=None, n=10):
    """Straight pin or pipe from a to b."""
    a, b = V(*a), V(*b)
    L = (b - a).length
    r1 = r0 if r1 is None else r1
    d = (b - a).normalized()
    rows = lathe(bm, [(0, 0), (r0, 0), (r1, L), (0, L)], facing(a, d, V(0, 1, 0) if abs(d.z) > 0.8 else ZAX), n)
    mark_pipe(bm, rows[1:3])



def box(bm, x0, x1, y0, y1, z0, z1, ch=0.08, top=1.0):
    """Chamfered block; top scales its upper face."""
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    loft(bm, [octo(cx, cy, hx, hy, ch, z0), octo(cx, cy, hx * top, hy * top, ch, z1)])



def stack(bm, rows):
    """Chamfered block from rows (z, cx, cy, hx, hy, chamfer)."""
    loft(bm, [octo(cx, cy, hx, hy, ch, z) for z, cx, cy, hx, hy, ch in rows])



def sleeve(bm, rows):
    """Like `stack`, without the end caps."""
    loft(bm, [octo(cx, cy, hx, hy, ch, z) for z, cx, cy, hx, hy, ch in rows], False, False)



def tube(bm, pts, r, n=8):
    """Bent pipe through points; r is one radius or one per point."""
    pts = [V(*p) for p in pts]
    r = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    ref, rows = V(1, 0, 0), []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = (ref - d * ref.dot(d)).normalized() if abs(ref.dot(d)) < 0.95 else V(0, 1, 0)
        y = d.cross(x)
        rows.append([p + (x * cos(2 * pi * k / n) + y * sin(2 * pi * k / n)) * r[i] for k in range(n)])
    mark_pipe(bm, loft(bm, rows))



def both(bm):
    """Add the mirror image of everything in bm (centre parts)."""
    c = bm.copy()
    c.transform(SM)
    me = bpy.data.meshes.new('tmp')
    c.to_mesh(me)
    c.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)



def normals(G):
    n, m = len(G), len(G[0])
    N_ = [[V(0, 0, 0) for _ in range(m)] for _ in range(n)]
    for i in range(n - 1):
        for j in range(m - 1):
            c = (G[i + 1][j + 1] - G[i][j]).cross(G[i + 1][j] - G[i][j + 1])
            if c.length > 1e-9:
                for a, b in ((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)):
                    N_[a][b] += c.normalized()
    return [[v.normalized() if v.length > 1e-6 else V(0, 0, 0) for v in r] for r in N_]



def shell(bm, G, out, th=0.07, off=0.0):
    """Solid plate from a grid of outer points (rows of equal length). out: rough outward direction. off lifts the whole plate."""
    G = [[V(*p) for p in r] for r in G]
    N_ = normals(G)
    s = 1 if sum((v.dot(V(*out)) for r in N_ for v in r)) > 0 else -1
    lay = bm.verts.layers.int.get('inner')
    A = [[bm.verts.new(p + v * s * off) for p, v in zip(r, q)] for r, q in zip(G, N_)]
    B = [[bm.verts.new(p + v * s * (off - th)) for p, v in zip(r, q)] for r, q in zip(G, N_)]
    for r in B:
        for v in r:
            v[lay] = 1
    n, m = len(G), len(G[0])
    for i in range(n - 1):
        for j in range(m - 1):
            for X in (A, B):
                q = [X[i][j], X[i][j + 1], X[i + 1][j + 1], X[i + 1][j]]
                f0, f1 = face(bm, [q[0], q[1], q[2]]), face(bm, [q[0], q[2], q[3]])
                if f0 and f1:
                    f0.normal_update()
                    f1.normal_update()
                    if abs(f0.normal.dot(f1.normal)) > 0.9995:
                        bmesh.ops.join_triangles(bm, faces=[f0, f1], angle_face_threshold=3.2, angle_shape_threshold=3.2)
    ring = [(0, j) for j in range(m)] + [(i, m - 1) for i in range(1, n)] + [(n - 1, j) for j in range(m - 2, -1, -1)] + [(i, 0) for i in range(n - 2, 0, -1)]
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        face(bm, [A[a][b], A[c][d], B[c][d], B[a][b]])



def samp(G, u, v, off=0.0, out=None):
    """Point on a grid; u along a row and v down the rows, both counted in cells."""
    i, j = min(int(v), len(G) - 2), min(int(u), len(G[0]) - 2)
    a, b = v - i, u - j
    q = [V(*G[i][j]), V(*G[i][j + 1]), V(*G[i + 1][j]), V(*G[i + 1][j + 1])]
    p = (q[0] * (1 - b) + q[1] * b) * (1 - a) + (q[2] * (1 - b) + q[3] * b) * a
    if off:
        n = (q[3] - q[0]).cross(q[2] - q[1]).normalized()
        p += n * off * (1 if n.dot(V(*out)) > 0 else -1)
    return p

RIDGE = ((-1, 1), (-0.80, 0.42), (-0.30, 0.06), (0, 0), (0.30, 0.06), (0.80, 0.42), (1, 1))      # section across a limb: (share of width, share of depth)
FLAT = ((-1, 1), (-0.92, 0.30), (-0.42, 0), (0.42, 0), (0.92, 0.30), (1, 1))


def guard(rows, prof=RIDGE, cx=0.0):
    """Grid for a limb plate. rows: (z, half width, y front, y edge, [height change per column] or None)."""
    G = []
    for z, w, yf, yb, dz in rows:
        G.append([V(cx + kx * w, yf + (yb - yf) * ky, z + (dz[i] if dz else 0)) for i, (kx, ky) in enumerate(prof)])
    return G



def leaf(bm, pts, x0, x1, bow=0.08, th=0.09):
    """Side plate: outline (y, z) in a plane of constant x, bowed outwards along a central ridge. x0 < x1 faces +x."""
    ys, zs = [p[0] for p in pts], [p[1] for p in pts]
    cy, cz = sum(ys) / len(ys), sum(zs) / len(zs)
    s = 1 if x1 > x0 else -1
    lay = bm.verts.layers.int.get('inner')
    A = [bm.verts.new(V(x0 + s * th, y, z)) for y, z in pts]
    B = [bm.verts.new(V(x0, y, z)) for y, z in pts]
    C = [bm.verts.new(V(x1 + s * bow, cy + (y - cy) * 0.45, cz + (z - cz) * 0.62)) for y, z in pts]
    for v in B:
        v[lay] = 1
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        face(bm, [A[i], A[j], C[j], C[i]])
        face(bm, [B[i], B[j], A[j], A[i]])
    face(bm, C)
    face(bm, B[::-1])



def tree(bm):
    """To cast strokes on what is already in bm."""
    bm.faces.ensure_lookup_table()
    return BVHTree.FromBMesh(bm)



def stroke(bm, tr, pts, w, d, lift=0.006, closed=False, step=0.10):
    """Flat ribbon cast onto a surface along d: panel lines and painted marks."""
    d = V(*d).normalized()
    P_ = [V(*p) for p in pts]
    if closed:
        P_.append(P_[0].copy())
    q = [P_[0]]
    for a, b in zip(P_, P_[1:]):
        n = max(1, int((b - a).length / step))
        q += [a + (b - a) * (i + 1) / n for i in range(n)]
    rows = []
    for i, p in enumerate(q):
        a, b = q[i - 1] if i else (q[-2] if closed else p), q[i + 1] if i + 1 < len(q) else (q[1] if closed else p)
        s = (b - a).cross(d).normalized() * w / 2
        r = []
        for e in (p - s, p + s):
            h = tr.ray_cast(e - d * 6, d, 12)
            r.append(h[0] - d * lift if h[0] else None)
        rows.append([bm.verts.new(x) for x in r] if None not in r else None)
    lay = bm.verts.layers.int.get('inner')
    for a, b in zip(rows, rows[1:]):
        if a and b:
            f = face(bm, [a[0], a[1], b[1], b[0]])
    for r in rows:
        for v in r or ():
            v[lay] = 1



# ---- joint parts: a full ball on the parent and a cup around the same point on the child, so that no rotation opens a gap ----
def aimed(c, ax):
    """Frame at c whose z looks along ax."""
    ax = V(*ax).normalized()
    return facing(c, ax, V(0, 1, 0) if abs(ax.z) > 0.8 else ZAX)



def ball(P, c, r, neck, L, rn=None, key='metal!', segs=16):
    """Ball at c on a neck that leaves along `neck` for L metres. A ball of more than 0.55 m needs 20 segs or more, like its cup:
    otherwise their flat faces cut each other when they turn."""
    M = aimed(c, neck)
    lathe(P[key], [(r * sin(pi * i / (segs // 2)), -r * cos(pi * i / (segs // 2))) for i in range(segs // 2 + 1)], M, segs)
    rn = rn or r * 0.5
    lathe(P['frame!'], [(0, r * 0.7), (rn, r * 0.7), (rn, L), (0, L)], M, 14)
    lathe(P['metal!'], [(rn, r * 1.12), (rn * 1.18, r * 1.14), (rn * 1.18, r * 1.26), (rn, r * 1.28)], M, 14)



def cup(P, c, r, ax, amax, th=0.11, key='frame', segs=16):
    """Shell around a ball of radius r, open on the side opposite to ax, edge at amax degrees from ax."""
    M, a = aimed(c, ax), [amax * i / (segs // 3) for i in range(segs // 3 + 1)]
    ri, ro = r + 0.018, r + th
    lathe(P[key], [(ri * sin(radians(t)), ri * cos(radians(t))) for t in a] + [(ro * sin(radians(t)), ro * cos(radians(t))) for t in reversed(a)], M, segs)



def piston(P, a, b, r, k=0.55):
    """Sleeve, bright rod and two end eyes."""
    a, b = V(*a), V(*b)
    rod(P['frame'], a, a + (b - a) * k, r, r, 10)
    rod(P['bronze!'], a + (b - a) * (k - 0.02), a + (b - a) * (k + 0.05), r * 1.12, r * 1.12, 10)
    rod(P['metal!'], a + (b - a) * k, b, r * 0.62, r * 0.62, 8)
    for p in (a, b):
        rod(P['frame!'], p - V(r, 0, 0), p + V(r, 0, 0), r * 1.35, r * 1.35, 10)



def drum(P, a, b, r, dot='bronze!', key='frame'):
    """Joint disc between a and b with a raised rim and a hub on the b face."""
    a, b = V(*a), V(*b)
    d, L = (b - a).normalized(), (b - a).length
    M = facing(a, d, V(0, 1, 0) if abs(d.z) > 0.8 else ZAX)
    lathe(P[key], [(0, 0), (r, 0), (r, L * 0.72), (r * 0.90, L), (r * 0.74, L), (r * 0.70, L * 0.80), (r * 0.42, L * 0.80), (r * 0.38, L * 0.94), (0, L * 0.94)], M, 16)
    if dot:
        lathe(P[dot], [(r * 0.20, L * 0.90), (r * 0.20, L * 1.0), (0, L * 1.0)], M, 10)



def phalanx(P, L, r0, r1, tip, drum=1.06, body=1.0, gap=1.02, bevel=0.4):
    """Finger segment along -z: hinge drum on the pin at the origin, tapered body, eye for the next pin or a rounded tip.
    drum, body: size of the hinge and of the body; gap: how far before the next pin the body ends, in radii.
    drum 0.86, gap 0.8 and bevel 0.22 give fingers that read as one piece instead of a string of beads."""
    lathe(P['frame!'], [(0, -r0 * 0.98), (r0 * drum, -r0 * 0.98), (r0 * drum, r0 * 0.98), (0, r0 * 0.98)], facing((0, 0, 0), (0, 1, 0)), 12)
    rows = [(-r0 * 0.5, r0 * 0.84), (-L * 0.45, (r0 + r1) / 2 * 1.02), (-L + r1 * (0.55 if tip else gap), r1)]
    if tip:
        rows.append((-L, r1 * 0.45))
    stack(P['frame'], [(z, 0, 0, w * body, w * body, w * body * bevel) for z, w in reversed(rows)])
    if not tip:
        rod(P['metal!'], (0, 0, -L + r1 * 1.2), (0, 0, -L), r1 * 0.6, r1 * 0.6, 8)

