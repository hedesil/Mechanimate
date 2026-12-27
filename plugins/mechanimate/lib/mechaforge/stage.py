"""Neutral studio: light, floor, a 1.75 m person, cameras, stills and contact sheets."""
import os
from math import cos, radians, sin
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from .mathkit import I4, V
from .shapes import lathe, rod

# azimuth (0 = front, + = from the machine's left), distance, camera height, target (along the image, height), vertical field of view, size.
# Written for a machine of 16 m and scaled with its height. `cameras` in mecha.json adds more or replaces these.
CAMS = dict(front=(0, 60, 8.0, (0, 8.05), 17.5, (1000, 1200)), q=(35, 60, 10.0, (0.1, 8.05), 17.5, (1000, 1200)), side=(90, 60, 8.0, (0.4, 8.05), 17.5, (1000, 1200)),
            sideR=(-90, 60, 8.0, (-0.4, 8.05), 17.5, (1000, 1200)), back=(180, 60, 9.0, (0, 8.05), 17.5, (1000, 1200)), bq=(145, 60, 12.0, (0, 8.6), 19.5, (1000, 1200)),
            bust=(28, 30, 15.0, (0.2, 13.2), 13, (1200, 1000)), hip=(22, 24, 9.0, (0, 9.8), 15, (1200, 1000)), knee=(40, 24, 7.0, (1.2, 5.6), 15, (1200, 1000)),
            foot=(40, 20, 3.5, (0.6, 1.5), 15, (1200, 1000)), ankle=(110, 20, 3.0, (0.9, 1.7), 15, (1200, 1000)), arm=(50, 24, 11, (2.0, 10.6), 17, (1000, 1200)),
            hand=(0, 24, 20, (0, 10.5), 17.5, (1200, 1000)))
FILM = dict(front=(0, 60, 7.5, 8.0, 17.5), side=(90, 60, 7.5, 8.0, 17.5), sideR=(-90, 60, 7.5, 8.0, 17.5), q=(42, 60, 11, 7.9, 18.5), feet=(60, 34, 3.2, 2.6, 13), bq=(150, 60, 12, 7.9, 18.5))


def material(name, col, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    return m


def mesh(bm, name, mat, env):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    env.objects.link(ob)
    return ob


def build(scene, height):
    """Everything of the studio goes into the collection `stage`, which is not exported."""
    S = height / 16
    env = bpy.data.collections.new('stage')
    scene.collection.children.link(env)
    w = bpy.data.worlds.new('studio')
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, link = nt.nodes.new, nt.links.new
    tc, sep, mp, ramp, bg1, bg2, lp, mix, out = (N(x) for x in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeMapRange', 'ShaderNodeValToRGB', 'ShaderNodeBackground',
                                                               'ShaderNodeBackground', 'ShaderNodeLightPath', 'ShaderNodeMixShader', 'ShaderNodeOutputWorld'))
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.0, (0.10, 0.10, 0.11, 1)
    el[1].position, el[1].color = 1.0, (0.95, 0.97, 1.0, 1)
    for p, c in ((0.48, 0.16), (0.56, 0.42), (0.75, 0.62)):
        el.new(p).color = (c, c, c * 1.04, 1)
    mp.inputs['From Min'].default_value, mp.inputs['From Max'].default_value = -1, 1
    link(tc.outputs['Generated'], sep.inputs[0])
    link(sep.outputs['Z'], mp.inputs['Value'])
    link(mp.outputs['Result'], ramp.inputs[0])
    link(ramp.outputs[0], bg1.inputs[0])
    bg1.inputs[1].default_value = 0.62
    bg2.inputs[0].default_value = (0.56, 0.555, 0.56, 1)
    link(lp.outputs['Is Camera Ray'], mix.inputs[0])
    link(bg1.outputs[0], mix.inputs[1])
    link(bg2.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])
    for name, loc, tgt, size, power, col in (('key', (-9, -20, 24), (0, 0, 9), 7, 7600, (1, 0.98, 0.95)), ('fill', (18, -16, 10), (0, 0, 8), 10, 2600, (0.90, 0.95, 1)),
                                             ('rim', (8, 18, 22), (0, 0, 11), 8, 4000, (0.92, 0.96, 1))):
        l = bpy.data.lights.new(name, 'AREA')
        l.size, l.energy, l.color = size * S, power * S * S, col
        ob = bpy.data.objects.new(name, l)
        env.objects.link(ob)
        ob.location = V(*loc) * S
        ob.rotation_euler = (V(*tgt) - V(*loc)).to_track_quat('-Z', 'Y').to_euler()
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=34 * S, segments=48)
    mesh(bm, 'Floor', material('stage_floor', (0.50, 0.495, 0.50), 0.9), env).is_shadow_catcher = True
    bm = bmesh.new()                                         # a person of 1.75 m, never scaled
    for sx in (-1, 1):
        rod(bm, (0.09 * sx, 0, 0), (0.09 * sx, 0, 0.85), 0.07, 0.09, 10)
        rod(bm, (0.24 * sx, 0, 1.40), (0.30 * sx, 0, 0.78), 0.05, 0.04, 8)
    lathe(bm, [(0, 0.82), (0.17, 0.84), (0.15, 1.1), (0.20, 1.40), (0.08, 1.48), (0, 1.48)], I4, 12)
    lathe(bm, [(0, 1.50), (0.07, 1.52), (0.105, 1.62), (0.07, 1.73), (0, 1.75)], I4, 12)
    mesh(bm, 'Person_1m75', material('stage_person', (0.75, 0.32, 0.08), 0.7), env).location = (4.6 * S, -4.2 * S, 0)
    cd = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cd)
    env.objects.link(cam)
    scene.camera = cam
    cd.sensor_fit, cd.clip_end = 'VERTICAL', 900
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    aim(CAMS['q'], S)


def aim(spec, S):
    """Point the camera; returns metres per pixel at the machine."""
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    az, d, h, (tx, tz), fov, size = spec
    a = radians(az)
    tgt = (V(cos(a), sin(a), 0) * tx + V(0, 0, tz)) * S
    cam.location = tgt + V(sin(a), -cos(a), 0) * d * S
    cam.location.z = h * S
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.angle_y = radians(fov)
    scene.render.resolution_x, scene.render.resolution_y = size


def fast():
    """Quick engine for films and sheets."""
    s = bpy.context.scene
    s.render.engine, s.eevee.taa_render_samples = 'BLENDER_EEVEE', 8
    bpy.data.objects['Floor'].is_shadow_catcher = False


def good(samples):
    """Path tracing on the graphics card; without one, the quick engine."""
    s, pr = bpy.context.scene, bpy.context.preferences.addons['cycles'].preferences
    for ty in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            pr.compute_device_type = ty
        except TypeError:
            continue
        pr.get_devices()
        if any(d.type == ty for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == ty
            s.render.engine, s.cycles.device, s.cycles.samples = 'CYCLES', 'GPU', samples
            s.cycles.use_denoising, s.cycles.max_bounces, s.render.use_persistent_data = True, 4, True
            return ty
    fast()
    s.eevee.taa_render_samples = 32
    return 'EEVEE'


def note(text, size=26):
    """Text burned into the lower left corner of the next renders."""
    r = bpy.context.scene.render
    for k in ('date', 'time', 'render_time', 'frame', 'frame_range', 'memory', 'hostname', 'camera', 'lens', 'scene', 'marker', 'filename', 'sequencer_strip'):
        setattr(r, 'use_stamp_' + k, False)
    r.use_stamp, r.use_stamp_labels, r.use_stamp_note, r.stamp_note_text = bool(text), False, True, text
    r.stamp_font_size, r.stamp_foreground, r.stamp_background = size, (0.05, 0.05, 0.05, 1), (0.8, 0.8, 0.8, 0.5)


def render(path, pct=100):
    r = bpy.context.scene.render
    r.resolution_percentage, r.filepath = pct, path
    bpy.ops.render.render(write_still=True)


# ---- pictures as arrays: rows from the bottom, RGBA 0..1 ----
def load(path, width=None, height=None):
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    if width:
        im.scale(width, height)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a


def resize(a, w, h):
    im = store(a)
    im.scale(w, h)
    b = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(b)
    bpy.data.images.remove(im)
    return b.reshape(h, w, 4)


def store(a):
    im = bpy.data.images.new('picture', a.shape[1], a.shape[0], alpha=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    return im


def save(a, path):
    im = store(a)
    im.filepath_raw, im.file_format = path, 'PNG'
    im.save()
    bpy.data.images.remove(im)


def into(a, w, h, grey=0.77):
    """Fit a picture into a tile of w x h without changing its shape."""
    k = min(w / a.shape[1], h / a.shape[0])
    b = resize(a, max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k)))
    out = np.full((h, w, 4), grey, np.float32)
    out[..., 3] = 1
    y, x = (h - b.shape[0]) // 2, (w - b.shape[1]) // 2
    al = b[..., 3:]
    out[y:y + b.shape[0], x:x + b.shape[1], :3] = b[..., :3] * al + out[y:y + b.shape[0], x:x + b.shape[1], :3] * (1 - al)
    return out


def sheet(tiles, cols, gap=6):
    """Contact sheet from pictures of one size, left to right and top to bottom."""
    h, w = tiles[0].shape[:2]
    rows = -(-len(tiles) // cols)
    out = np.full((rows * (h + gap) - gap, cols * (w + gap) - gap, 4), 0.25, np.float32)
    out[..., 3] = 1
    for i, t in enumerate(tiles):
        r, c = rows - 1 - i // cols, i % cols
        out[r * (h + gap):r * (h + gap) + h, c * (w + gap):c * (w + gap) + w] = t
    return out
