"""Frames for the videos, and contact sheets of a clip. forge.py splits the frames over several processes and joins them with ffmpeg.
walk: the cycle at game speed, from the front and the side.  moves: turns, and starts that go on to a walk and a stop."""
import json
import os
import bpy
from mathutils import Matrix
from . import contract, stage
from .build import draft_mark, open_built, show
from .contract import FPS, STOP_PHASE
from .machine import STRIDE
from .mathkit import T
from .state import Folder

WALK = contract.WALK_FRAMES - 1
CYCLE, GAIT_SPEED = STRIDE.cycle, STRIDE.speed
SHOWN = round(CYCLE / GAIT_SPEED * FPS)                        # video frames per cycle
VIEWS = dict(walk=('front', 'side'), moves=('q', 'feet'))
SIZE = (640, 720)


def shots(rig, kind):
    """[(label, clip, frame, place of the machine)]"""
    if kind == 'walk':
        return [('Walk, %.1f m/s' % (GAIT_SPEED * STRIDE.tempo), 'Walk', 1 + WALK * i / SHOWN, T((0, -CYCLE * i / SHOWN, 0))) for i in range(SHOWN)]
    out, moves = [], json.loads(rig['moves'])

    def clip(lab, name, at):
        n = contract.CLIPS[name]['frames']
        out.extend((lab, name, f, at) for f in range(1, n))
        show(rig, name)
        bpy.context.scene.frame_set(n)
        return at @ rig.pose.bones['root'].matrix @ rig.data.bones['root'].matrix_local.inverted()
    for name, walk in (('Turn_L90', 0), ('Turn_R180', 0), ('Start_L', 1 / 6 + 0.5), ('Start_R', 1 / 6), ('TurnWalk_R90', 1 / 6), ('TurnWalk_L180', 1 / 6)):
        lab = name + (', Walk, Stop' if walk else '')
        at = clip(lab, name, Matrix())
        if walk:
            u, n = (moves[name]['end'][1] - 1) / WALK, round(walk * CYCLE / GAIT_SPEED * FPS)
            out.extend((lab, 'Walk', 1 + ((u + walk * i / n) % 1) * WALK, at @ T((0, -walk * CYCLE * i / n, 0))) for i in range(n))
            at = clip(lab, 'Stop_L' if abs((u + walk) % 1 - STOP_PHASE['L']) < 0.01 else 'Stop_R', at @ T((0, -walk * CYCLE, 0)))
        out.extend((lab, 'Idle', f, at) for f in range(1, 11))
    return out


def grid():
    """Lines every 2 m that stay on the ground, to see any sliding."""
    v, fs = [], []
    for i in range(-30, 31):
        for sx, sy, cx, cy in ((60, 0.03, 0, 2 * i), (0.03, 60, 2 * i, 0)):
            fs.append(tuple(range(len(v), len(v) + 4)))
            v += [(cx + x * sx, cy + y * sy, 0.004) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    me = bpy.data.meshes.new('grid')
    me.from_pydata(v, [], fs)
    me.materials.append(stage.material('grid', (0.2, 0.2, 0.21)))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('Grid', me))


RIGID = []                                                     # (part, bone, place in the rest pose)


def loosen(rig):
    """Move whole parts instead of their vertices: every part has one bone, and the graphics card then keeps its meshes."""
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.parent == rig:
            place, bone = o.matrix_world.copy(), o.vertex_groups[0].name
            o.modifiers.clear()
            o.parent, o.matrix_world = None, place
            RIGID.append((o, bone, rig.data.bones[bone].matrix_local.inverted() @ rig.matrix_world.inverted() @ place))


def shoot(rig, shot, view, S, mark, path):
    lab, clip, f, at = shot
    show(rig, clip)
    rig.matrix_world = at
    bpy.context.scene.frame_set(int(f), subframe=f - int(f))
    for o, bone, place in RIGID:
        o.matrix_world = at @ rig.pose.bones[bone].matrix @ place
    body = at @ rig.pose.bones['root'].matrix.translation
    body.z = 0
    az, d, h, z, fov = stage.FILM[view]
    stage.aim((az, d, h, (0, z), fov, SIZE), S)
    bpy.context.scene.camera.location += body
    bpy.data.objects['Floor'].location = body
    stage.note(mark + lab, 20)
    stage.render(path)


def ready():
    folder = Folder(os.environ['MECHA_DIR'])
    rig, _ = open_built(folder)
    stage.fast()
    grid()
    loosen(rig)
    return folder, rig, folder.data['height'] / 16


def main(args):
    """args: walk|moves, number of this process, how many there are, folder for the frames"""
    folder, rig, S = ready()
    kind, i, n, out = args[0], int(args[1]), int(args[2]), args[3]
    mark = draft_mark(folder)
    bpy.context.scene.render.image_settings.compression = 5
    for k, s in list(enumerate(shots(rig, kind)))[i::n]:
        for v in VIEWS[kind]:
            shoot(rig, s, v, S, mark, os.path.join(out, '%s_%s_%04d.png' % (kind, v, k)))


def sheet(args):
    """args: Walk:side:8,Start_L:q:8 (clip:view:pictures; one row each), file"""
    folder, rig, S = ready()
    mark, tiles, rows = draft_mark(folder), [], [r.split(':') for r in args[0].split(',')]
    cols, tmp = max(int(r[2]) for r in rows), args[1] + '.part.png'
    for name, view, n in rows:
        n, last = int(n), contract.CLIPS[name]['frames'] - 1
        for i in range(n):
            t = last * i / (n if name in ('Walk', 'Idle') else n - 1)
            on = CYCLE * t / last if name == 'Walk' else 0
            shoot(rig, ('%s  %s' % (name, '%.2f of the cycle' % (t / last) if name == 'Walk' else '%.2f s' % (t / FPS)), name, 1 + t, T((0, -on, 0))), view, S, mark, tmp)
            tiles.append(stage.into(stage.load(tmp), 400, 450))
        tiles += [tiles[-1] * 0 + 0.77] * (cols - n)
    os.remove(tmp)
    stage.save(stage.sheet(tiles, cols), args[1])
