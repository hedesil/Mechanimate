"""Materials and rigid parts. Every part belongs to exactly one bone and is written once: `part('Fin', 'shin_*', P)` builds both sides.
The weighted-normal step is adapted from AnyMachine (MIT, see LICENSE-THIRD-PARTY)."""
import random
from math import radians
import bmesh
import bpy
from .machine import *
from .mathkit import *
from .shapes import face
from .skeleton import REST
from .surfaces import PAINT

SCN = COL = None
MATS = {}
PARTS = {}                         # name -> (object, bone)
JOINTS = []                        # (name, parent bone, child bone, ball radius)
PISTONS = []                       # (name, sleeve bone, rod bone, length of the sleeve, of the rod, radius): see joints.telescope
PIPES = []                         # (part, points in the rest pose, radius) of every rod and tube
WEAR = DATA.get('wear') or {}      # material -> the paler one that its bevels carry
RND = random.Random(DATA.get('seed', 4))


def setup(scene, collection):
    """Before shape.py runs: where the parts go, and the materials of mecha.json."""
    global SCN, COL
    SCN, COL = scene, collection
    for n, spec in DATA.materials.items():
        m = bpy.data.materials.new(DATA.get('material_prefix', NAME + '_') + n)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*spec.color, 1)
        b.inputs['Metallic'].default_value = spec.metallic
        b.inputs['Roughness'].default_value = spec.roughness
        if spec.get('glow'):
            b.inputs['Emission Color'].default_value = (*spec.color, 1)
            b.inputs['Emission Strength'].default_value = spec.glow
        m.diffuse_color = (*spec.color, 1)
        MATS[n] = m


class Pal(dict):
    """material name -> bmesh. Endings: '!' skips the bevel, '~' keeps bends under 50 degrees round (for curved forms), '~!' does both."""
    def __missing__(self, k):
        self[k] = bmesh.new()
        self[k].verts.layers.int.new('inner')         # hidden vertices: no bevel there
        self[k].verts.layers.int.new('pipe')          # see shapes.mark_pipe
        self[k].faces.layers.int.new('paint')         # another material on single faces: see surfaces.PAINT
        self[k].edges.layers.int.new('crisp')         # an edge that stays crisp however flat it is
        return self[k]


def piece(name, bm, material, bevel, soft=False):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    lay, crisp, tint = bm.verts.layers.int.get('inner'), bm.edges.layers.int.get('crisp'), bm.faces.layers.int.get('paint')
    bw = bm.edges.layers.float.new('bevel_weight_edge')
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0.0) < radians(50 if soft else 17 if bevel > 0 else 32) and not e[crisp]
        e[bw] = 0.0 if e.smooth or e.calc_face_angle(0.0) < radians(12 if e[crisp] else 30) or len(e.link_faces) != 2 or any(v[lay] for v in e.verts) else 1.0
    others, first = sorted({f[tint] for f in bm.faces} - {0}), 2 if material in WEAR and bevel > 0 else 1
    for f in bm.faces if others else ():
        f.material_index = first + others.index(f[tint]) if f[tint] else 0
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    me.materials.append(MATS[material])
    if material in WEAR and bevel > 0:
        me.materials.append(MATS[WEAR[material]])
    for i in others:
        me.materials.append(MATS[PAINT[i - 1]])
    if bevel > 0:
        m = ob.modifiers.new('bev', 'BEVEL')
        m.width, m.segments, m.limit_method, m.use_clamp_overlap = bevel * K, 1, 'WEIGHT', True
        m.material = 1 if material in WEAR else -1
    m = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
    m.keep_sharp, m.weight = True, 60
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me2
    for an in ('inner', 'pipe', 'bevel_weight_edge', 'paint', 'crisp'):
        if an in me2.attributes:
            me2.attributes.remove(me2.attributes[an])
    bpy.data.meshes.remove(me)
    return ob


def note_pipes(name, bm, place):
    """Remember the centre line of every rod and tube, after all the changes that shape.py made to it."""
    lay, seen = bm.verts.layers.int['pipe'], set()
    for v in bm.verts:
        if not v[lay] or v in seen:
            continue
        rings, todo = {}, [v]
        seen.add(v)
        while todo:
            a = todo.pop()
            rings.setdefault(a[lay], []).append(a.co)
            for b in (e.other_vert(a) for e in a.link_edges):
                if b[lay] and b not in seen:
                    seen.add(b)
                    todo.append(b)
        mid = {i: sum(r, V(0, 0, 0)) / len(r) for i, r in rings.items()}
        PIPES.append((name, [[round(x, 5) for x in place @ mid[i]] for i in sorted(mid)], round(max((p - mid[i]).length for i, r in rings.items() for p in r), 5)))


def make(name, bone, P, world, mirror):
    obs = []
    fr = REST[bone]
    for key, bm in P.items():
        if not len(bm.faces):
            continue
        b2 = bm.copy()
        if world:                    # authored in rest-pose world space (left side), pivot removed here
            b2.transform((T(REST[bone[:-1] + 'L' if mirror else bone].translation / K)).inverted())
        if bone.startswith('toe'):   # toe parts are authored in the foot frame
            b2.transform(T(-V(*TOE_J)))
        if mirror:
            b2.transform(SM)
        b2.transform(Matrix.Scale(K, 4))
        note_pipes(name, b2, fr)
        obs.append(piece(name, b2, key.rstrip('!~'), 0 if key.endswith('!') else DATA.bevel, '~' in key))
        b2.free()
    if not obs:
        raise RuntimeError('part %s has no faces' % name)
    if name in PARTS:
        raise RuntimeError('two parts are called %s' % name)
    ob = obs[0]
    if len(obs) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
    ob.name = ob.data.name = name
    ob.matrix_world = fr
    PARTS[name] = (ob, bone)


def part(name, bone, P, world=False):
    """Turn the bmeshes of P into one mesh on one bone. A bone ending in '_*' builds the left part and its mirror.
    world: P is written where it stands in the rest pose (left side); otherwise around the joint of the bone (toes: around the ankle)."""
    if bone.endswith('_*'):
        for sd, s in SIDES:
            make('%s_%s' % (name, sd), bone[:-1] + sd, P, world, s < 0)
    else:
        make(name, bone, P, world, False)
    for bm in P.values():
        bm.free()


def chips(P, src, n, key='bronze!', size=0.065, keep=None):
    """Small worn flakes near the edges of the large faces of an armour piece."""
    bm = P[src]
    bm.normal_update()
    fs = [f for f in bm.faces if f.calc_area() > 0.05 and not any(v[bm.verts.layers.int['inner']] for v in f.verts) and (keep is None or keep(f))]
    if not fs:
        return
    for _ in range(n):
        f = RND.choice(fs)
        e = RND.choice(list(f.edges))
        a, b = e.verts[0].co, e.verts[1].co
        if (b - a).length < 0.25:
            continue
        c, t = f.calc_center_median(), (b - a).normalized()
        nn = f.normal
        inw = nn.cross(t).normalized()
        if inw.dot(c - a) < 0:
            inw = -inw
        o = a + (b - a) * RND.uniform(0.15, 0.85) + inw * RND.uniform(0.045, 0.09) + nn * 0.005
        L, W = size * RND.uniform(0.5, 1.3), size * RND.uniform(0.15, 0.4)
        face(P[key], [P[key].verts.new(o + t * x * L + inw * y * W) for x, y in ((-1, -0.3), (0.2, -1), (1, 0.1), (0.1, 0.8))])



def joint(name, parent, child, r):
    """Tell the check that `child` turns in `parent`; r is the radius of the ball, 0 for a pin."""
    JOINTS.append((name, parent, child, r * K))


def bind(rig):
    """Rigid skinning: all the vertices of a part follow its bone."""
    for n, (ob, b) in PARTS.items():
        vg = ob.vertex_groups.new(name=b)
        vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
        mw = ob.matrix_world.copy()
        ob.parent = rig
        ob.matrix_world = mw
        ob.modifiers.new('Armature', 'ARMATURE').object = rig
