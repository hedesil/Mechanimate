"""Joint machinery that reads as a machine and still never opens. The ball and cup of `shapes` can stay inside; these parts go around them.
Every size is an argument in metres at authored_height, so that two machines do not get the same knee.

Round about one axis (elbow, knee): `barrel` on the parent, `saddle` on the child, `wheel` at both ends.
Round about a point (waist, neck, ankle): `core` on the child between two `socket`s, or `gaiter` over a ball and cup.
Between two bones: `telescope`, a piston whose ends stay on both of them."""
from math import asin, cos, degrees, pi, radians, sin, sqrt
from . import poses, skeleton
from .machine import DATA, K
from .mathkit import V, facing, frame
from .parts import PISTONS, Pal, part
from .shapes import box, face, lathe, loft, octo, plate
from .surfaces import form, oval

AIR = 0.014                        # between surfaces that turn in each other


def x_axis(c):
    """Frame at c whose z is the axis of a knee or an elbow."""
    return facing(c, (1, 0, 0))


def barrel(P, c, r, half, key='frame!', ribs=3, groove=0.06, segs=24):
    """Hinge drum about the x axis, 2 * half wide, with ribs running around it. On the parent; the `saddle` of the child turns on it."""
    prof, w = [(0, -half)], 2 * half / ribs
    for i in range(ribs):
        a = -half + w * i
        e = min(w * 0.16, 0.04)
        prof += [(r * (1 - groove), a), (r, a + e), (r, a + w - e), (r * (1 - groove), a + w)]
    lathe(P[key], prof + [(0, half)], x_axis(c), segs)


def saddle(P, c, r, half, front, back, th=0.10, key='frame', steps=5):
    """Cradle on the child around a barrel of radius r: from `front` degrees forwards to `back` degrees backwards, counted from straight down.
    When the child folds back by b degrees, its rear edge comes to back + b: keep that under 180 minus half the neck of the parent."""
    c, n = V(*c), max(4, round((front + back) / 14))
    ri = (r + AIR) / cos(radians((front + back) / n / 2))
    rows = []
    for i in range(n + 1):
        a = radians(-back + (front + back) * i / n)
        t = th * (0.55 if i in (0, n) else 1.0)
        d, bev = V(0, -sin(a), -cos(a)), min(th * 0.3, half * 0.3)
        rows.append([c + V(x, 0, 0) + d * q for x, q in ((-half, ri), (half, ri), (half, ri + t - bev), (half - bev, ri + t), (-half + bev, ri + t), (-half, ri + t - bev))])
    loft(P[key], rows)


def wheel(P, c, out, r, w, key='frame~', hub='bronze!', rim=0.24, dish=0.35):
    """Large joint disc with a round tyre and a sunk hub, looking along `out` from c. rim: width of the tyre and dish: depth of the hollow, as shares."""
    M, ri = facing(c, out, V(0, 1, 0) if abs(V(*out).normalized().z) > 0.8 else V(0, 0, 1)), r * (1 - rim)
    lathe(P[key], [(0, 0), (r * 0.93, 0), (r, w * 0.22), (r, w * 0.66), (r * 0.95, w * 0.90), (r * 0.88, w), (ri * 1.05, w), (ri, w * 0.92), (ri * 0.94, w * (1 - dish)), (0, w * (1 - dish))], M, 28)
    h = r * 0.42
    lathe(P[hub], [(h * 1.12, w * (1 - dish) - 0.01), (h * 1.12, w * 0.80), (h * 0.95, w * 0.92), (h * 0.55, w * 0.98), (0, w)], M, 20)


def cheek(P, s, x, z, r, top, half, key='frame', th=0.09, y=0.0):
    """Side plate of a fork in limb space: round about the pin at height z, `half` wide at height `top`. s: side, x: distance from the middle."""
    M, up = frame(V(x * s, y, 0), x=V(0, s, 0), y=V(0, 0, 1)), 1 if top > z else -1
    plate(P[key], [(r * cos(radians(t)), z - up * r * sin(radians(t))) for t in range(0, 181, 20)] + [(-half, top), (half, top)], M, th, 0.03)


def core(P, c0, r0, c1, r1, waist=0.92, squash=0.86, ribs=3, key='frame', power=2.6):
    """One solid trunk segment between two joints, for an abdomen or a neck: a ball zone at each end that turns in the `socket` of the neighbour,
    and between them a ribbed body as wide as the balls (times `waist`) and squash times as deep. On the bone of c0."""
    c0, c1 = V(*c0), V(*c1)
    d, L = (c1 - c0).normalized(), (c1 - c0).length
    M = facing(c0, d, V(0, 1, 0))
    for r, at, way in ((r0, 0.0, 1), (r1, L, -1)):                            # both zones reach past the equator, into the sockets
        prof = [(0, at - way * r * 0.86)] + [(r * sqrt(max(0.0, 1 - q * q)), at + way * r * q) for q in (-0.86, -0.7, -0.5, -0.25, 0, 0.2, 0.4)] + [(0, at + way * r * 0.4)]
        lathe(P[key + '~!'], prof, M, 28)
    a, b = r0 * 0.14, L - r1 * 0.14
    h = (b - a) / ribs
    for i in range(ribs):
        z0, k = a + h * i, (i + 0.5) / ribs
        w = (r0 + (r1 - r0) * k) * waist
        rows = [(z0, 0.90), (z0 + h * 0.16, 1.0), (z0 + h * 0.84, 1.0), (z0 + h, 0.90)]
        loft(P[key], [[M @ p for p in oval(z, 0, 0, w * q, w * q * squash, power, 20)] for z, q in rows])


def socket(P, c, r, way, depth, rx, ry, height, key='frame', power=3.0, segs=24):
    """Collar around a ball zone of `core`: its inside is a ball around c, its outside a rounded block rx by ry. way: +1 opens upwards (pelvis), -1 downwards
    (chest). It reaches from the equator (`height` over it) down to `depth` below it."""
    c, ri = V(*c), (r + AIR) / cos(pi / segs)
    hi, lo = min(height, r * 0.5), -min(depth, r * 0.9)
    zs = [hi + (lo - hi) * i / 5 for i in range(6)]
    inner = [oval(0, 0, 0, sqrt(ri * ri - z * z), sqrt(ri * ri - z * z), 2, segs) for z in zs]
    outer = [oval(0, 0, 0, rx * q, ry * q, power, segs) for q in (0.97, 1.0, 1.0, 0.92)]
    oz = [hi, hi - (hi - lo) * 0.12, lo + (hi - lo) * 0.25, lo]
    loop = [[c + V(p.x, p.y, way * z) for p in ring] for ring, z in list(zip(outer, oz))[::-1] + list(zip(inner, zs)) + [(outer[3], lo)]]
    vr = [[P[key].verts.new(p) for p in ring] for ring in loop[:-1]]
    for a, b in zip(vr, vr[1:] + vr[:1]):
        for i in range(segs):
            j = (i + 1) % segs
            face(P[key], [a[i], a[j], b[j], b[i]])


def gaiter(P, c, r, axis, a0, a1, rings=3, step=0.035, key='frame~', segs=24):
    """Sleeve of overlapping rings around a ball joint: ball zones about c, each a `step` larger than the one before, from a0 to a1 degrees off `axis`.
    It turns with its bone and closes the space between a cup and the armour. r: its first radius (radius of the ball + 0.12 clears the usual cup)."""
    M = facing(c, axis, V(0, 1, 0) if abs(V(*axis).normalized().z) > 0.8 else V(0, 0, 1))
    w = (a1 - a0) / rings
    for i in range(rings):
        ri, hi, lo = r + step * (rings - 1 - i), a0 + w * (i + 1), a0 + w * (i - 0.25)
        ro, q = ri + step * 1.25, [lo + (hi - lo) * j / 3 for j in range(4)]
        lathe(P[key], [(ri * sin(radians(t)), ri * cos(radians(t))) for t in q] + [(ro * sin(radians(t)), ro * cos(radians(t))) for t in q[::-1]] + [(ri * sin(radians(q[0])), ri * cos(radians(q[0])))], M, segs)


def wedge(P, key, low, high, th, bevel=0.0):
    """Trapezoid plate between two edges: low and high are (left point, right point) seen from outside; th goes inwards. For throat, struts and brackets."""
    a, b, d, c = V(*low[0]), V(*low[1]), V(*high[0]), V(*high[1])
    n = (b - a).cross(d - a).normalized()
    if bevel:
        m = (a + b + c + d) / 4
        q = [p + (m - p).normalized() * bevel for p in (a, b, c, d)]
        loft(P[key], [[p - n * th for p in (a, b, c, d)], [p - n * bevel for p in (a, b, c, d)], q])
    else:
        loft(P[key], [[p - n * th for p in (a, b, c, d)], [a, b, c, d]])


# ---- pistons between two bones ----
def telescope(name, r, share=0.5, case='metal', rod='bronze', eyes='frame', segs=12):
    """Builds both halves of the piston `name` of mecha.json, `pistons`: a sleeve on the first bone and a rod on the second one. The library turns each of
    them towards the other in every frame, so the ends never leave their bones. r: radius of the sleeve; share: its part of the length.
    The lengths come from all the test poses; if the travel is too long for one sleeve and one rod, the build stops and says the numbers."""
    base = name.rstrip('*').rstrip('_')
    link = next((q for q in skeleton.PISTONS if q[0] == base), None)
    if link is None:
        raise RuntimeError('telescope: mecha.json has no pistons.%s' % name)
    d = []
    for n in ['rest'] + list(DATA.poses):
        W = skeleton.solve(poses.pose(n))
        d += [(W[a].translation - W[b].translation).length / K for q in skeleton.PISTONS if q[0] == base for a, b in (q[1:3],)]
    lo, hi, rest = min(d) * 0.95, max(d) * 1.03, d[0]                           # clips go a little beyond the poses
    eye, hold = r * 1.25, r * 1.6
    out = lo - eye * 1.3                                                            # as long as the shortest pose lets it be
    sleeve = min(max(rest * share, hi + hold - out), lo - eye * 1.3)
    if sleeve + out < hi + hold:
        raise RuntimeError('piston %s: it goes from %.2f to %.2f m; one sleeve and one rod can only double their length. Move its ends closer to the joint' % (name, lo, hi))
    ends = '_*' if name.endswith('*') else ''
    P, x = Pal(), V(1, 0, 0)
    inner = r * 0.64
    lathe(P[case + '!'], [(0, -r * 0.6), (r * 0.8, -r * 0.6), (r, -r * 1.4), (r, -sleeve + r * 1.2), (r * 1.16, -sleeve + r * 1.1), (r * 1.16, -sleeve + r * 0.1), (r * 1.04, -sleeve), (inner, -sleeve), (inner, -eye * 0.95), (0, -eye * 0.95)], frame(V(0, 0, 0), x=x, z=V(0, 0, 1)), segs)
    lathe(P[eyes + '!'], [(0, -r * 0.8), (eye, -r * 0.8), (eye, r * 0.8), (0, r * 0.8)], facing((0, 0, 0), x), segs)
    part('%s_Sleeve' % base.capitalize(), base + '_sleeve' + ends, P)
    P = Pal()
    q = inner - 0.012 / max(K, 1e-6) if inner > 0.03 else inner * 0.8
    lathe(P[rod + '!'], [(0, 0), (q, 0), (q, out - r * 0.2), (q * 0.7, out), (0, out)], frame(V(0, 0, 0), x=x, z=V(0, 0, 1)), segs)
    lathe(P[eyes + '!'], [(0, -r * 0.75), (eye * 0.92, -r * 0.75), (eye * 0.92, r * 0.75), (0, r * 0.75)], facing((0, 0, 0), x), segs)
    part('%s_Rod' % base.capitalize(), base + '_rod' + ends, P)
    PISTONS.append((base, base + '_sleeve' + ends, base + '_rod' + ends, sleeve * K, out * K, r * K))


def lug(P, c, r, w, into, key='frame', th=0.05):
    """Fork that holds the eye of a piston at c and leaves w free on each side of it: two cheeks and a foot that reaches to the point `into` inside its part.
    r: half height of the cheeks. The piston can swing in it without touching; w = radius of the piston + 0.015 fits."""
    c, q = V(*c), V(*into)
    d, far = (q - c).normalized(), (q - c).length
    x = V(1, 0, 0) if abs(d.x) < 0.8 else V(0, 1, 0)
    x = (x - d * x.dot(d)).normalized()
    y = d.cross(x)
    foot = min(r * 1.9, far * 0.6)

    def slab(x0, x1, rows):
        loft(P[key], [[c + d * t + x * a + y * r * k * b for a, b in ((x0, -1), (x1, -1), (x1, 1), (x0, 1))] for t, k in rows])
    for s in (-1, 1):
        slab(*sorted((w * s, (w + th) * s)), ((-r * 0.6, 0.6), (-r * 0.1, 0.95), (foot + th * 0.5, 1.1)))
    slab(-w - th, w + th, ((foot, 1.1), (far, 1.25)))
