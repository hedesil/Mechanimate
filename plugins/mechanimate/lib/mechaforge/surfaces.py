"""Curved forms that stay curved: a smooth surface through a few points, armour plates cut out of it with paint that follows the curve, and
rounded solids. Use them where the drawing is round; `loft`, `stack` and `shell` stay for what the drawing makes of flat facets."""
from math import asin, atan2, cos, degrees, pi, sin
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from .mathkit import V
from .shapes import face, loft

PAINT = []                         # names of materials that `panel` and `tint` put on single faces; the face layer `paint` holds index + 1


def paint_id(key):
    key = key.rstrip('!~')
    if key not in PAINT:
        PAINT.append(key)
    return PAINT.index(key) + 1


def slope(a, b, c):
    """Tangent at b for one metre of path, from its neighbours; uneven steps do not make it overshoot."""
    h0, h1 = (b - a).length, (c - b).length
    if h0 < 1e-6 or h1 < 1e-6:
        return (c - a) / max(h0 + h1, 1e-9)
    return ((b - a) / h0 * h1 + (c - b) / h1 * h0) / (h0 + h1)


def along(pts, t, breaks=(), closed=False):
    """Point at t (counted in points) of a smooth line through pts; it may have a corner at the points of `breaks`."""
    n = len(pts)
    last = n if closed else n - 1
    i = min(int(t), last - 1)
    s = t - i
    a, b = pts[i], pts[(i + 1) % n]
    if s < 1e-9 or (b - a).length < 1e-7:
        return a.copy()
    if s > 1 - 1e-9:
        return b.copy()
    h, j = (b - a).length, (i + 1) % n
    ta = slope(pts[i - 1], a, b) * h if (closed or i > 0) and i not in breaks else None
    tb = slope(a, b, pts[(i + 2) % n]) * h if (closed or i + 2 < n) and j not in breaks else None
    if ta is None and tb is None:
        return a.lerp(b, s)
    if ta is None:
        ta = (b - a) * 1.5 - tb * 0.5
    if tb is None:
        tb = (b - a) * 1.5 - ta * 0.5
    s2, s3 = s * s, s * s * s
    return a * (2 * s3 - 3 * s2 + 1) + ta * (s3 - 2 * s2 + s) + b * (3 * s2 - 2 * s3) + tb * (s3 - s2)


def curve_through(pts, k=4, breaks=()):
    """A finer smooth line through 2D or 3D points, k steps between two of them: profiles for `lathe`, outlines, pipes."""
    v = [V(p[0], p[1], p[2] if len(p) > 2 else 0) for p in pts]
    out = [along(v, i / k, breaks) for i in range((len(v) - 1) * k)] + [v[-1]]
    return [tuple(p)[:len(pts[0])] for p in out]


class Surface:
    """Smooth surface through a grid of points (rows of equal length). A place on it is (u, v): columns and rows, counted in cells.
    ridges: columns, folds: rows where the drawing has a crisp edge; everywhere else it is round. out: rough direction of the outside at its middle."""
    def __init__(s, grid, out=(0, -1, 0), ridges=(), folds=()):
        s.G = [[V(*p) for p in r] for r in grid]
        s.n, s.m, s.ridges, s.folds, s.known = len(s.G), len(s.G[0]), tuple(ridges), tuple(folds), {}
        if any(len(r) != s.m for r in s.G):
            raise ValueError('Surface: every row needs the same number of points')
        s.sign = 1
        mid = s.normal((s.m - 1) * 0.5 + 0.013, (s.n - 1) * 0.5 + 0.013)
        s.sign = 1 if mid.dot(V(*out)) >= 0 else -1

    def at(s, u, v, off=0.0):
        k = round(u, 6), round(v, 6)
        if k not in s.known:
            u, v = min(max(u, 0), s.m - 1), min(max(v, 0), s.n - 1)
            i = min(int(v), s.n - 2)
            lo, hi = max(i - 1, 0), min(i + 3, s.n)
            col = [along(s.G[r], u, s.ridges) for r in range(lo, hi)]
            s.known[k] = along(col, v - lo, [f - lo for f in s.folds])
        p = s.known[k]
        return p + s.normal(u, v) * off if off else p.copy()

    def normal(s, u, v):
        e = 0.02
        for grow in (1, 4, 12):                              # where a grid ends in a point, look a little further inside
            q = e * grow
            cu, cv = (min(max(x, q), top - 1 - q) if grow > 1 else x for x, top in ((u, s.m), (v, s.n)))
            n = (s.at(min(cu + q, s.m - 1), cv) - s.at(max(cu - q, 0), cv)).cross(s.at(cu, min(cv + q, s.n - 1)) - s.at(cu, max(cv - q, 0)))
            if n.length > 1e-7:
                return n.normalized() * s.sign
        return V(0, 0, 0)

    def shift(s, u, v, way, d):
        """The place d metres from (u, v) in the direction `way`, along the surface."""
        e = 0.03
        a, b = (min(u + e, s.m - 1), max(u - e, 0)), (min(v + e, s.n - 1), max(v - e, 0))
        su, sv = (s.at(a[0], v) - s.at(a[1], v)) / (a[0] - a[1]), (s.at(u, b[0]) - s.at(u, b[1])) / (b[0] - b[1])
        w = way.normalized() * d
        uu, uv, vv = su.dot(su) + 1e-6, su.dot(sv), sv.dot(sv) + 1e-6
        det = max(uu * vv - uv * uv, 1e-9)
        x, y = w.dot(su), w.dot(sv)
        return u + (x * vv - y * uv) / det, v + (y * uu - x * uv) / det

    def offset(s, path, d, closed=False, step=(0.25, 0.25)):
        """The path moved d metres sideways on the surface: to the right of its direction in (u, v) with v downwards; a negative d goes left."""
        q, n = pieces([tuple(p) for p in path], step, closed), 0
        n, out = len(q), []
        for i, (u, v) in enumerate(q):
            a, b = q[i - 1] if i or closed else q[0], q[(i + 1) % n] if i + 1 < n or closed else q[-1]
            here, side = s.at(u, v), []
            for x, y in ((a, (u, v)), ((u, v), b)):
                t = s.at(*y) - s.at(*x)
                if t.length > 1e-7:
                    side.append(s.normal(u, v).cross(t.normalized()) * s.sign)
            w = sum(side, V(0, 0, 0))
            k = max(w.normalized().dot(side[0]), 0.5) if side and w.length > 1e-6 else 1
            out.append(s.shift(u, v, w, d / k) if w.length > 1e-6 else (u, v))
        return out

    def band(s, path, d):
        """Polygon between an open path and its copy d metres to the side: trims and stripes of constant width."""
        return pieces([tuple(p) for p in path], (0.25, 0.25), False) + s.offset(path, d)[::-1]


def whole(rows):
    """Grid of the left half, every row starting on the middle plane (x = 0) -> the grid of both halves. One surface has no seam in the middle, two mirrored panels do.
    The middle becomes column m = points per half row - 1; the left half keeps u -> m + u."""
    return [[V(-p[0], p[1], p[2]) for p in r[:0:-1]] + [V(*p) for p in r] for r in rows]


def twice(poly, m, joined=False):
    """Paint of the left half of a `whole` surface -> polygons for both halves. joined: it begins and ends on the middle plane and becomes one polygon."""
    a, b = [(m + u, v) for u, v in poly], [(m - u, v) for u, v in poly]
    return [a + b[::-1]] if joined else [a, b]


def inside(p, poly):
    c, (x, y) = False, p
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def pieces(poly, step, closed=True):
    out, ends = [], poly[1:] + poly[:1] if closed else poly[1:]
    for a, b in zip(poly, ends):
        n = max(1, round(max(abs(b[0] - a[0]) / step[0], abs(b[1] - a[1]) / step[1])))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out if closed else out + [poly[-1]]


def mesh_plan(S, trim, lines, fine):
    """Triangles in (u, v) that respect the outline, the lines of the paint and the crisp edges."""
    step = 1 / fine[0], 1 / fine[1]
    pts, edges = [], []

    def chain(q, closed):
        at = len(pts)
        pts.extend(q)
        edges.extend((at + i, at + i + 1) for i in range(len(q) - 1))
        if closed:
            edges.append((at + len(q) - 1, at))
    chain(trim, True)
    for q in lines:
        chain(q, True)
    for u in S.ridges:
        if 0 < u < S.m - 1:
            chain(pieces([(u, 0), (u, S.n - 1)], step, False), False)
    for v in S.folds:
        if 0 < v < S.n - 1:
            chain(pieces([(0, v), (S.m - 1, v)], step, False), False)
    segs = [(pts[a][0] * fine[0], pts[a][1] * fine[1], pts[b][0] * fine[0], pts[b][1] * fine[1]) for a, b in edges]

    def near(x, y):
        for x0, y0, x1, y1 in segs:
            if min(x0, x1) - 0.4 > x or max(x0, x1) + 0.4 < x or min(y0, y1) - 0.4 > y or max(y0, y1) + 0.4 < y:
                continue
            dx, dy = x1 - x0, y1 - y0
            t = min(1, max(0, ((x - x0) * dx + (y - y0) * dy) / max(dx * dx + dy * dy, 1e-12)))
            if (x - x0 - dx * t) ** 2 + (y - y0 - dy * t) ** 2 < 0.13:
                return True
        return False
    for i in range((S.n - 1) * fine[1] + 1):
        for j in range((S.m - 1) * fine[0] + 1):
            if inside((j / fine[0], i / fine[1]), trim) and not near(j, i):
                pts.append((j / fine[0], i / fine[1]))
    v2, _, tris, *_ = delaunay_2d_cdt([Vector((u * fine[0], v * fine[1])) for u, v in pts], edges, [], 0, 1e-4)
    v2 = [(p.x / fine[0], p.y / fine[1]) for p in v2]
    keep = []
    for t in tris:
        a, b, c = (v2[i] for i in t)
        if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) * fine[0] * fine[1] > 1e-5 and inside(((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3), trim):
            keep.append(tuple(t))
    return v2, keep


def panel(P, S, key, th=0.08, paint=(), trim=None, border=None, fine=(3, 3), edge=0.025, lining=None):
    """Armour plate cut out of a Surface: one mesh, smooth, with a rounded rim.
    paint: [(material, polygon in (u, v), lift)]: the colour changes exactly along the polygon and the shading does not notice; a lift raises that
    area by so many metres (trims), a negative one sinks it (slits). Later ones cover earlier ones. trim: outline in (u, v), otherwise all of it.
    border: (material, metres wide, lift): a trim of constant width along the whole outline, over all other paint.
    fine: triangles per cell across and down. lining: another material for the inside."""
    bm = P[key.rstrip('!~') + '~!']
    base, tint, crisp, hide = key.rstrip('!~'), bm.faces.layers.int['paint'], bm.edges.layers.int['crisp'], bm.verts.layers.int['inner']
    step = 1 / fine[0], 1 / fine[1]
    rim = pieces([tuple(p) for p in trim] if trim else [(0, 0), (S.m - 1, 0), (S.m - 1, S.n - 1), (0, S.n - 1)], step)
    areas = [(a[0].rstrip('!~'), [tuple(p) for p in a[1]], a[2] if len(a) > 2 else 0.0) for a in paint]
    field = None
    if border:
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(rim, rim[1:] + rim[:1]))
        field = S.offset(rim, border[1] if area > 0 else -border[1], True, step)
    v2, tris = mesh_plan(S, rim, [pieces(a[1], step) for a in areas] + ([field] if field else []), fine)
    at, nn, up = {}, {}, {}

    def place(i):
        if i not in at:
            at[i], nn[i] = S.at(*v2[i]), S.normal(*v2[i])
        return at[i], nn[i]

    def top(i, lift):
        if (i, lift) not in up:
            p, n = place(i)
            up[i, lift] = bm.verts.new(p + n * lift)
        return up[i, lift]
    sides = {}
    for t in tris:
        c = sum(v2[i][0] for i in t) / 3, sum(v2[i][1] for i in t) / 3
        k, lift = base, 0.0
        for name, poly, l in areas:
            if inside(c, poly):
                k, lift = name, l
        if field and not inside(c, field):
            k, lift = border[0].rstrip('!~'), border[2] if len(border) > 2 else 0.0
        if S.sign < 0:
            t = t[::-1]
        f = face(bm, [top(i, lift) for i in t])
        if f is None:
            continue
        f[tint] = 0 if k == base else paint_id(k)
        for a, b in zip(t, t[1:] + t[:1]):
            sides[a, b] = k, lift
    for (a, b), (k, lift) in sides.items():
        other = sides.get((b, a))
        if other and other[1] < lift - 1e-9:                                  # the step between two heights of paint
            f = face(bm, [top(a, lift), top(a, other[1]), top(b, other[1]), top(b, lift)])
            if f:
                f[tint] = 0 if k == base else paint_id(k)
        if other and any(abs(v2[a][0] - x) < 1e-4 and abs(v2[b][0] - x) < 1e-4 for x in S.ridges) or other and any(abs(v2[a][1] - x) < 1e-4 and abs(v2[b][1] - x) < 1e-4 for x in S.folds):
            e = bm.edges.get((top(a, lift), top(b, lift)))
            if e:
                e[crisp] = 1
    border = {a: b for a, b in sides if (b, a) not in sides}
    back = {b: a for a, b in border.items()}
    low, deep = {}, {}
    for a in border:
        p, n = place(a)
        w = V(0, 0, 0)
        for x, y in ((back.get(a), a), (a, border[a])):
            if x is not None:
                w += (place(y)[0] - place(x)[0]).cross(n).normalized()
        w = w.normalized() * edge * min(1.6, 2 / max(w.length, 0.5)) if w.length > 1e-6 else w
        low[a], deep[a] = bm.verts.new(p + w - n * edge), bm.verts.new(p + w * 0.6 - n * th)
        deep[a][hide] = 1
    for a, b in border.items():
        k, lift = sides[a, b]
        for q in ((top(b, lift), top(a, lift), low[a], low[b]), (low[b], low[a], deep[a], deep[b])):
            f = face(bm, q)
            if f:
                f[tint] = 0 if k == base else paint_id(k)
        if a in back:
            was = sides[back[a], a]
            if abs(was[1] - lift) > 1e-9:
                f = face(bm, [top(a, lift), top(a, was[1]), low[a]])
                if f:
                    k = max((was, (k, lift)), key=lambda q: q[1])[0]
                    f[tint] = 0 if k == base else paint_id(k)
    coarse = max(1, fine[0] // 2), max(1, fine[1] // 2)                       # the inside needs no paint and fewer triangles
    ring, a = [], next(iter(border))
    order, seen = [], set()
    while a in border and a not in seen:
        seen.add(a)
        order.append(a)
        a = border[a]
    if len(order) == len(border):
        ring = [v2[i] for i in order]
        w2, inner = mesh_plan(S, ring, [], coarse)
        same = {(round(v2[i][0], 4), round(v2[i][1], 4)): deep[i] for i in order}
    else:                                                                     # an outline that touches itself: use the triangles of the outside
        w2, inner, same = v2, tris, {(round(v2[i][0], 4), round(v2[i][1], 4)): deep[i] for i in border}
    vs = {}
    for t in inner:
        q = []
        for i in t:
            if i not in vs:
                k = round(w2[i][0], 4), round(w2[i][1], 4)
                vs[i] = same.get(k)
                if vs[i] is None:
                    vs[i] = bm.verts.new(S.at(*w2[i]) - S.normal(*w2[i]) * th)
                    vs[i][hide] = 1
            q.append(vs[i])
        f = face(bm, q if S.sign < 0 else q[::-1])
        if f:
            f[tint] = paint_id(lining) if lining else 0


def oval(z, cx, cy, hx, hy, power=2.4, n=16):
    """Ring for `form` or `loft`: a circle or ellipse for power 2, a rounded rectangle for 3 to 6."""
    out = []
    for i in range(n):
        a = 2 * pi * (i + 0.5) / n
        c, s = cos(a), sin(a)
        r = (abs(c) ** power + abs(s) ** power) ** (-1 / power)
        out.append(V(cx + hx * c * r, cy + hy * s * r, z))
    return out


def colour(bm, vr, paint, down=1, across=1):
    """paint(row, column) -> material or None for the cells between rings, counted in the rings and points that were given."""
    lay = bm.faces.layers.int['paint']
    for i, (a, b) in enumerate(zip(vr, vr[1:])):
        for j in range(len(a)):
            k = paint(i // down, j // across)
            if k:
                q = {a[j], a[(j + 1) % len(a)], b[(j + 1) % len(a)], b[j]}
                for f in a[j].link_faces if len(q) > 2 else ():
                    if set(f.verts) == q:
                        f[lay] = paint_id(k)


def hull(P, key, rings, paint=None, caps=(True, True)):
    """`loft` with colour areas: one closed body whose flat facets belong together, for a trunk or a block that changes colour. paint: see `colour`."""
    vr = loft(P[key], rings, *caps)
    if paint:
        colour(P[key], vr, paint)


def form(P, key, rings, along_=3, around=1, ridges=(), folds=(), caps=(True, True), M=None, paint=None):
    """Rounded solid through rings of equal length: the smooth relative of `loft`. ridges: columns, folds: rings with a crisp edge.
    along_, around: steps between two rings and between two points of a ring. M places it; without it the rings stand where they are written."""
    bm = P[key if '~' in key else key + '~']
    R = [[V(*p) for p in r] for r in rings]
    n = len(R[0])
    fine = [[along(r, j / around, ridges, True) for j in range(n * around)] for r in R]
    cols = [[r[j] for r in fine] for j in range(n * around)]
    rows = [[along(c, i / along_, folds) for c in cols] for i in range((len(R) - 1) * along_)] + [fine[-1]]
    if M:
        rows = [[M @ p for p in r] for r in rows]
    vr, crisp = loft(bm, rows, *caps), bm.edges.layers.int['crisp']
    for i, a in enumerate(vr):
        for j, v in enumerate(a):
            if i % along_ == 0 and i // along_ in folds or i in (0, len(vr) - 1):
                e = bm.edges.get((v, a[(j + 1) % len(a)])) if v != a[(j + 1) % len(a)] else None
                if e:
                    e[crisp] = 1
            if j % around == 0 and j // around in ridges and i + 1 < len(vr) and v != vr[i + 1][j]:
                e = bm.edges.get((v, vr[i + 1][j]))
                if e:
                    e[crisp] = 1
    if paint:
        colour(bm, vr, paint, along_, around)


def wrap(P, key, rings, th, lip=0.02, **more):
    """Hollow rounded sleeve: the outside goes through the rings, the inside runs th metres nearer to their middles. Gauntlets, thigh cuffs, collars.
    A ring need not be level: give its points different heights where the edge of the sleeve rises."""
    R = [[V(*p) for p in r] for r in rings]

    def shrink(r, d):
        c = sum(r, V(0, 0, 0)) / len(r)
        return [p - (p - c).normalized() * min(d, (p - c).length * 0.9) for p in r]
    k = [shrink(r, th) for r in R]
    n = len(R)
    loop = R + [shrink([p + (p - q).normalized() * lip if (p - q).length > 1e-6 else p for p, q in zip(R[-1], R[-2])], th / 2)] + k[::-1]
    loop.append(shrink([p + (p - q).normalized() * lip if (p - q).length > 1e-6 else p for p, q in zip(R[0], R[1])], th / 2))
    loop.append(R[0])
    form(P, key, loop, folds=(0, n - 1, n, n + 1, 2 * n, 2 * n + 1), caps=(False, False), **more)


def dome(P, key, c, rx, ry, rz, th=0.08, low=0.0, power=2.4, turn=None, lining=None, segs=32, rows=9, hem=None):
    """Hollow rounded cap: pauldrons, shoulder domes, knee caps, hatches. c: middle of its base, rx ry rz: radii, up along z; turn: a rotation (Rx, Ry, Rz) of the whole.
    low: how far it goes on under the middle, as a share of rz. power: 2 is a ball, 3 and more a rounded box. hem(angle in degrees from +x) -> metres to add to the
    height of the lower edge there, for a cap that is longer at one side."""
    bm, M = P[key.rstrip('!~') + '~!'], (turn or Matrix.Identity(4)).copy()
    M.translation = V(*c)
    tint_, hide, end = bm.faces.layers.int['paint'], bm.verts.layers.int['inner'], pi / 2 + (asin(min(low, 0.95)) if low else 0)

    def ring(t, d):
        out, z = [], cos(t)
        r = sin(t)
        r = r if power == 2 or t > pi / 2 else (1 - abs(z) ** power) ** (1 / power)
        for p in oval(0, 0, 0, 1, 1, power, segs):
            q = V(p.x * (rx - d) * r, p.y * (ry - d) * r, z * (rz - d))
            if hem:
                a = degrees(atan2(p.y * ry, p.x * rx))
                q.z += hem(a) * max(0.0, t / end - 0.35) / 0.65
            out.append(M @ q)
        return out
    outer = [ring(end * (i / rows) ** 0.9, 0) for i in range(rows + 1)]
    outer[0] = [M @ V(0, 0, rz)] * segs
    inner = [ring(end * (i / rows) ** 0.9, th) for i in range(rows + 1)]
    inner[0] = [M @ V(0, 0, rz - th)] * segs
    middle = [(a + b) / 2 + (M.to_3x3() @ V(0, 0, -1)) * th * 0.3 for a, b in zip(outer[-1], inner[-1])]

    def verts(r):
        one = {}
        return [one.setdefault(tuple(round(x, 5) for x in p), None) or one.__setitem__(tuple(round(x, 5) for x in p), bm.verts.new(p)) or one[tuple(round(x, 5) for x in p)] for p in r]
    vr = [verts(r) for r in outer + [middle] + inner[::-1]]
    for i, (a, b) in enumerate(zip(vr, vr[1:])):
        for j in range(segs):
            f = face(bm, [a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]])
            if f and lining and i > rows + 1:
                f[tint_] = paint_id(lining)
    for r in vr[rows + 2:]:
        for v in r:
            v[hide] = 1


def tint(P, key, other, where):
    """Give another material to the faces of P[key] whose centre passes where(centre): colour areas of one solid, without a second skin."""
    bm = P[key]
    lay = bm.faces.layers.int['paint']
    for f in bm.faces:
        if where(f.calc_center_median()):
            f[lay] = paint_id(other)
