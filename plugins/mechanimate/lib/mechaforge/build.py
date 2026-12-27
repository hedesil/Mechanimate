"""build: shape.py and mecha.json -> .blend and draft .glb.  stills: pictures of a built machine."""
import json
import os
import sys
import time
import bpy
from . import contract, stage
from .state import VERSION, Folder, sha


def export(rig, parts, actions, path):
    """Skinned meshes, armature and one clip per action, sampled at every frame."""
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [rig] + parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    ad = rig.animation_data
    ad.action = None
    for act in actions:
        tr = ad.nla_tracks.new()
        tr.name = act.name
        tr.strips.new(act.name, 1, act).action_slot = act.slots[0]
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=False, export_skins=True, export_yup=True, export_animations=True,
                              export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1, export_extras=False)
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)


def model(folder):
    """Runs shape.py, then rig and clips."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = contract.FPS
    for note in (contract.advice(folder.data), contract.character(folder.data)):
        if note:
            print('NOTE ' + note)
    col = bpy.data.collections.new(folder.name)
    scene.collection.children.link(col)
    from . import parts, poses, skeleton
    parts.setup(scene, col)
    hooks = {'__name__': 'shape', '__file__': folder.path('shape.py')}
    with open(folder.path('shape.py'), encoding='utf-8') as f:
        exec(compile(f.read(), folder.path('shape.py'), 'exec'), hooks)
    rig = skeleton.build_rig(col)
    parts.bind(rig)
    from . import clips
    data = {n: poses.bone_data(poses.pose(n)) for n in ['rest'] + list(poses.DATA.poses)}
    if skeleton.WARN:
        raise RuntimeError('test poses: ' + '; '.join(sorted(skeleton.WARN)))
    clips.prepare(hooks)
    acts = clips.build_clips()
    rig['poses'], rig['joints'], rig['pipes'], rig['moves'], rig['k'] = json.dumps(data), json.dumps(parts.JOINTS), json.dumps(parts.PIPES), json.dumps(clips.move_info()), skeleton.K
    rig['pistons'] = json.dumps(parts.PISTONS)
    rig['plugin'] = VERSION
    stage.build(scene, poses.HEIGHT)
    tris = sum(len(p.vertices) - 2 for ob, b in parts.PARTS.values() for p in ob.data.polygons)
    print('MODEL %d parts, %d bones, %d triangles, %d clips' % (len(parts.PARTS), len(skeleton.BONES), tris, len(acts)))
    return rig, [p[0] for p in parts.PARTS.values()], list(acts.values())


def show(rig, clip):
    """Make a clip the active one."""
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()                           # Idle and Walk have no keys for the root
    act = bpy.data.actions[clip]
    rig.animation_data.action, rig.animation_data.action_slot = act, act.slots[0]


def main(args):
    folder, t0 = Folder(os.environ['MECHA_DIR']), time.time()
    if '--from-blend' in args:
        bpy.ops.wm.open_mainfile(filepath=folder.blend, load_ui=False)
        rig = bpy.data.objects[contract.RIG]
        parts = [o for o in bpy.context.scene.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
        acts = [bpy.data.actions[n] for n in contract.CLIPS if n in bpy.data.actions]
    else:
        rig, parts, acts = model(folder)
        show(rig, 'Idle')
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, contract.IDLE_FRAMES
        bpy.context.scene.frame_set(1)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=folder.blend, check_existing=False)
    export(rig, parts, acts, folder.draft)
    r = folder.report()
    r.update(machine=folder.name, plugin=VERSION, build=dict(sources=folder.sources(), blend=sha(folder.blend), draft=sha(folder.draft), from_blend='--from-blend' in args))
    folder.save(r)
    print('BUILT in %.1f s' % (time.time() - t0))


# ---- stills ----
def open_built(folder):
    bpy.ops.wm.open_mainfile(filepath=folder.blend, load_ui=False)
    rig = bpy.data.objects[contract.RIG]
    return rig, json.loads(rig['poses'])


def apply(rig, pose):
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.location, pb.rotation_quaternion = pose[pb.name]


def draft_mark(folder):
    return 'DRAFT, not approved   ' if folder.doubts() else ''


def stills(args):
    """args: pose:camera[:label] ...  --out folder  --pct 60  --samples 32"""
    opt = {a: args[args.index(a) + 1] for a in ('--out', '--pct', '--samples') if a in args}
    folder = Folder(os.environ['MECHA_DIR'])
    rig, poses = open_built(folder)
    cams, S = dict(stage.CAMS, **folder.data.get('cameras', {})), folder.data['height'] / 16
    stage.good(int(opt.get('--samples', 32)))
    mark = draft_mark(folder)
    for item in args[:args.index('--out')]:
        po, cam, label = (item.split(':') + [''])[:3]
        apply(rig, poses[po])
        stage.aim(cams[cam], S)
        stage.note(mark + (label or po).replace('_', ' '), 26)
        stage.render(os.path.join(opt['--out'], item.replace(':', '-') + '.png'), int(opt.get('--pct', 100)))
