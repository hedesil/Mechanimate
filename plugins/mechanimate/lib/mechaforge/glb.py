"""Compare two GLB files: parts, triangles, materials, bones, hierarchy, vertices and clips. Plain Python, no Blender.

    python glb.py old.glb new.glb [--vertex 0.0001] [--clip 0.0001]

Vertices are compared by position, in any order, in both directions. Clips are compared as the matrix of every bone at every key of both files:
the largest distance between both at the bone and one metre along its axes. Exit code 1 if anything differs by more than the tolerances (metres)."""
import array
import json
import math
import struct
import sys

SIZE = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
KIND = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
FULL = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535}


def trs(t, q, s):
    x, y, z, w = q
    r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)), (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    return tuple(tuple(r[i][j] * s[j] for j in range(3)) + (t[i],) for i in range(3))


def mul(a, b):
    return tuple(tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + (a[i][3] if j == 3 else 0) for j in range(4)) for i in range(3))


class Glb:
    def __init__(self, path):
        data = open(path, 'rb').read()
        if data[:4] != b'glTF':
            raise ValueError(path + ' is not a GLB file')
        n = struct.unpack_from('<I', data, 12)[0]
        self.j, self.bin = json.loads(data[20:20 + n]), data[28 + n:]
        self.nodes = self.j.get('nodes', [])
        self.parent = {c: i for i, x in enumerate(self.nodes) for c in x.get('children', ())}
        self.cache = {}

    def read(self, i):
        """An accessor as a list of tuples of numbers."""
        if i in self.cache:
            return self.cache[i]
        a = self.j['accessors'][i]
        v = self.j['bufferViews'][a['bufferView']]
        k, kind = SIZE[a['type']], KIND[a['componentType']]
        w = k * struct.calcsize(kind)
        step, at = v.get('byteStride', w), v.get('byteOffset', 0) + a.get('byteOffset', 0)
        raw = self.bin[at:at + step * a['count']] if step == w else b''.join(self.bin[at + step * j:at + step * j + w] for j in range(a['count']))
        flat = array.array(kind, raw[:w * a['count']])
        if a.get('normalized'):
            flat = [x / FULL[a['componentType']] for x in flat]
        out = self.cache[i] = list(zip(*[iter(flat)] * k))
        return out

    def name(self, i):
        return self.nodes[i].get('name', '#%d' % i)

    def bones(self):
        """bone -> parent node, by name."""
        return {self.name(i): self.name(self.parent[i]) if i in self.parent else None for s in self.j.get('skins', ()) for i in s['joints']}

    def parts(self):
        """name -> triangles, material names, vertex positions, bones used."""
        out = {}
        for i, x in enumerate(self.nodes):
            if 'mesh' not in x:
                continue
            tris, mats, pos, used = 0, [], [], set()
            joints = [self.name(k) for k in self.j['skins'][x['skin']]['joints']] if 'skin' in x else []
            for p in self.j['meshes'][x['mesh']]['primitives']:
                tris += self.j['accessors'][p['indices']]['count'] // 3
                mats.append(self.j['materials'][p['material']]['name'] if 'material' in p else None)
                pos += self.read(p['attributes']['POSITION'])
                if joints:
                    used |= {joints[a] for js, ws in zip(self.read(p['attributes']['JOINTS_0']), self.read(p['attributes']['WEIGHTS_0'])) for a, b in zip(js, ws) if b > 1e-6}
            out[self.name(i)] = dict(tris=tris, mats=sorted(map(str, mats)), pos=pos, bones=used)
        return out

    def materials(self):
        return {m['name']: json.dumps({k: v for k, v in m.items() if k != 'name'}, sort_keys=True) for m in self.j.get('materials', ())}

    def clips(self):
        return {a['name']: a for a in self.j.get('animations', ())}

    def times(self, clip):
        return sorted({round(t[0], 5) for s in clip['samplers'] for t in self.read(s['input'])})

    def poses(self, clip, times):
        """For each time: node name -> world matrix."""
        tracks = {}
        for c in clip['channels']:
            s = clip['samplers'][c['sampler']]
            tracks[c['target']['node'], c['target']['path']] = [t[0] for t in self.read(s['input'])], self.read(s['output']), s.get('interpolation', 'LINEAR')
        order, seen = [], set()

        def visit(i):
            if i not in seen:
                if i in self.parent:
                    visit(self.parent[i])
                seen.add(i)
                order.append(i)
        for i in range(len(self.nodes)):
            visit(i)
        at = dict.fromkeys(tracks, 0)
        for t in times:
            world = {}
            for i in order:
                x = self.nodes[i]
                v = dict(translation=x.get('translation', (0, 0, 0)), rotation=x.get('rotation', (0, 0, 0, 1)), scale=x.get('scale', (1, 1, 1)))
                for path in v:
                    if (i, path) in tracks:
                        ts, vs, how = tracks[i, path]
                        k = at[i, path]
                        while k + 1 < len(ts) and ts[k + 1] <= t + 1e-6:
                            k += 1
                        at[i, path] = k
                        a = vs[k]
                        if how != 'STEP' and k + 1 < len(ts) and t > ts[k] + 1e-6:
                            f, b = (t - ts[k]) / (ts[k + 1] - ts[k]), vs[k + 1]
                            if path == 'rotation' and sum(p * q for p, q in zip(a, b)) < 0:
                                b = [-p for p in b]
                            a = [p + (q - p) * f for p, q in zip(a, b)]
                            if path == 'rotation':
                                n = math.sqrt(sum(p * p for p in a))
                                a = [p / n for p in a]
                        v[path] = a
                m = trs(v['translation'], v['rotation'], v['scale'])
                world[i] = mul(world[self.parent[i]], m) if i in self.parent else m
            yield {self.name(i): m for i, m in world.items()}


def farthest(a, b, tol):
    """Largest distance from a point of a to the nearest one of b; searched up to 5 x tol, beyond that it is inf."""
    c, grid = tol * 5, {}
    for p in set(b):
        grid.setdefault(tuple(int(x // c) for x in p), []).append(p)
    worst = 0.0
    for p in set(a):
        k = tuple(int(x // c) for x in p)
        d = min((math.dist(p, q) for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1) for q in grid.get((k[0] + i, k[1] + j, k[2] + l), ())), default=math.inf)
        worst = max(worst, d if d <= c else math.inf)
    return worst


def apart(a, b):
    """Distance between two matrices, at the origin and one metre along each axis."""
    d = [[a[i][j] - b[i][j] for j in range(4)] for i in range(3)]
    return max(math.sqrt(sum((d[i][3] + (d[i][j] if j < 3 else 0)) ** 2 for i in range(3))) for j in range(4))


def compare(old, new, vertex=1e-4, clip=1e-4):
    """Returns (problems, numbers)."""
    a, b, bad = Glb(old), Glb(new), []

    def same(what, x, y):
        for k in sorted(set(x) | set(y), key=str):
            if k not in x or k not in y:
                bad.append('%s %s is only in the %s file' % (what, k, 'new' if k in y else 'old'))
            elif x[k] != y[k]:
                bad.append('%s %s differs: %s, now %s' % (what, k, x[k], y[k]))
    pa, pb = a.parts(), b.parts()
    for key in ('tris', 'mats', 'bones'):
        same({'tris': 'triangles of', 'mats': 'materials of', 'bones': 'bones of'}[key], {n: p[key] for n, p in pa.items()}, {n: p[key] for n, p in pb.items()})
    same('material', a.materials(), b.materials())
    same('bone', a.bones(), b.bones())
    same('skins', {'number': len(a.j.get('skins', ()))}, {'number': len(b.j.get('skins', ()))})
    num = dict(parts=len(pb), triangles=sum(p['tris'] for p in pb.values()), bones=len(b.bones()), materials=len(b.materials()), clips=len(b.clips()), identical=open(old, 'rb').read() == open(new, 'rb').read())
    worst = (0.0, None)
    for n in set(pa) & set(pb):
        d = max(farthest(pa[n]['pos'], pb[n]['pos'], vertex), farthest(pb[n]['pos'], pa[n]['pos'], vertex))
        worst = max(worst, (d, n), key=lambda x: x[0])
        if d > vertex:
            bad.append('vertices of %s are up to %s m apart' % (n, 'more than %g' % (vertex * 5) if d == math.inf else '%.5f' % d))
    num['worst_vertex_m'] = worst
    ca, cb = a.clips(), b.clips()
    same('clip', {n: round(a.times(c)[-1] - a.times(c)[0], 3) for n, c in ca.items()}, {n: round(b.times(c)[-1] - b.times(c)[0], 3) for n, c in cb.items()})
    worst, bones = (0.0, None, None, None), set(a.bones()) & set(b.bones())
    rest = max([apart(p[n], q[n]) for p, q in zip(a.poses(dict(channels=[], samplers=[]), [0]), b.poses(dict(channels=[], samplers=[]), [0])) for n in bones] or [0])
    num['worst_rest_bone_m'] = rest
    if rest > vertex:
        bad.append('the skeleton at rest is up to %.5f m apart' % rest)
    for n in sorted(set(ca) & set(cb)):
        ts = sorted(set(a.times(ca[n])) | set(b.times(cb[n])))
        here = (0.0, None, None, None)
        for t, p, q in zip(ts, a.poses(ca[n], ts), b.poses(cb[n], ts)):
            here = max([here] + [(apart(p[k], q[k]), n, k, t) for k in bones], key=lambda x: x[0])
        worst = max(worst, here, key=lambda x: x[0])
        if here[0] > clip:
            bad.append('clip %s: bone %s is %.5f m apart at %.3f s' % (n, here[2], here[0], here[3]))
    num['worst_clip_bone_m'] = worst
    return bad, num


def main(args):
    opt = {k: float(args[args.index(k) + 1]) if k in args else 1e-4 for k in ('--vertex', '--clip')}
    bad, num = compare(args[0], args[1], opt['--vertex'], opt['--clip'])
    for k, v in num.items():
        print('%-18s %s' % (k, v))
    print('\n'.join(['DIFFERENT'] + bad) if bad else 'THE SAME within %g m for vertices and %g m for clips' % (opt['--vertex'], opt['--clip']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
