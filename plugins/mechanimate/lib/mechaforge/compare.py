"""Pieces of the concept sheet beside renders from matching cameras, and how much both outlines overlap.

The number is a hint, not a verdict. Both outlines are brought to the same height and then shifted sideways to their best fit, so it says
nothing about size or place. Sheets are drawn or painted with perspective, poses and mistakes of their own: 0.9 is very close, 0.75 is normal for the
same shape under another perspective. It is meaningless where the crop cuts the machine, for close-ups, and where the sheet has no plain background."""
import os
import bpy
import numpy as np
from . import stage
from .build import apply, draft_mark, open_built
from .state import Folder

TILE = (520, 620)
HIGH = 240                         # pixels: height at which outlines are compared


def outline(rgb):
    """Mask of the machine in a crop with a plain background: what differs from the colours of its border, the largest connected piece.
    Small holes are pale paint and are filled; large ones are real gaps, for example between the legs."""
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    back = np.median(border, axis=0)
    m = np.abs(rgb - back).max(-1) > max(0.10, 2.5 * float(np.median(np.abs(border - back).max(-1))))
    m = biggest(m)
    holes = ~m & ~spread(~m, edge=True)
    while holes.any():
        one = spread(holes, start=tuple(np.argwhere(holes)[0]))
        holes &= ~one
        if one.sum() < 0.01 * m.sum():
            m = m | one
    return m


def spread(free, edge=False, start=None):
    """Cells of `free` connected with the start cell, or with the edge."""
    seen = np.zeros_like(free)
    if edge:
        seen[0], seen[-1], seen[:, 0], seen[:, -1] = free[0], free[-1], free[:, 0], free[:, -1]
    else:
        seen[start] = True
    todo = list(zip(*np.nonzero(seen)))
    h, w = free.shape
    while todo:
        y, x = todo.pop()
        for b, a in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= b < h and 0 <= a < w and free[b, a] and not seen[b, a]:
                seen[b, a] = True
                todo.append((b, a))
    return seen


def biggest(m):
    best, left = np.zeros_like(m), m.copy()
    while left.sum() > best.sum():
        one = spread(left, start=tuple(np.argwhere(left)[0]))
        left &= ~one
        if one.sum() > best.sum():
            best = one
    return best


def cut(m):
    """The mask without its margins, HIGH pixels tall."""
    ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    if not len(ys):
        return np.zeros((HIGH, 1), bool)
    m = m[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    a = np.repeat(m[..., None].astype(np.float32), 4, 2)
    return stage.resize(a, max(1, round(m.shape[1] * HIGH / m.shape[0])), HIGH)[..., 0] > 0.5


def fit(a, b):
    """(overlap, a, b) of two masks of the same height at the best sideways shift."""
    w = a.shape[1] + 2 * b.shape[1]
    A = np.zeros((HIGH, w), bool)
    A[:, b.shape[1]:b.shape[1] + a.shape[1]] = a
    best = (-1.0, None)
    for x in range(0, w - b.shape[1] + 1, 1):
        both = (A[:, x:x + b.shape[1]] & b).sum()
        v = both / (a.sum() + b.sum() - both)
        if v > best[0]:
            best = (float(v), x)
    B = np.zeros_like(A)
    B[:, best[1]:best[1] + b.shape[1]] = b
    return best[0], A, B


def main(args):
    """args: file of the picture, file for the numbers, [names of views, separated by commas]"""
    import json
    folder = Folder(os.environ['MECHA_DIR'])
    spec = folder.data['compare']
    only = args[2].split(',') if len(args) > 2 else None
    src = stage.load(folder.path(spec['sheet']))
    rig, poses = open_built(folder)
    stage.good(24)
    scene, cams, S = bpy.context.scene, dict(stage.CAMS, **folder.data.get('cameras', {})), folder.data['height'] / 16
    scene.render.film_transparent = True
    for n in ('Floor', 'Person_1m75'):
        bpy.data.objects[n].hide_render = True
    mark, tiles, out, tmp = draft_mark(folder), [], [], args[0] + '.part.png'
    for v in spec['views']:
        if only and v['name'] not in only:
            continue
        x, y, w, h = v['crop']
        crop = src[src.shape[0] - y - h:src.shape[0] - y, x:x + w]
        if v.get('mirror'):
            crop = crop[:, ::-1]
        apply(rig, poses[v['pose']])
        stage.aim(cams[v['camera']], S)
        stage.note('')
        stage.render(tmp)
        shot = stage.load(tmp)
        small = stage.resize(crop, max(1, round(w * 300 / h)), 300)
        a, b = cut(outline(small[..., :3])), cut(shot[..., 3] > 0.5)
        o, A, B = fit(a, b)
        ink = np.ones(A.shape + (4,), np.float32)
        ink[A & B], ink[A & ~B], ink[B & ~A] = (0.35, 0.35, 0.35, 1), (0.9, 0.25, 0.2, 1), (0.2, 0.4, 0.9, 1)
        xs = np.nonzero((A | B).any(0))[0]
        tiles += [stage.into(crop, *TILE), stage.into(shot, *TILE), stage.into(ink[:, xs[0]:xs[-1] + 1], *TILE, grey=1.0)]
        out.append(dict(view=v['name'], overlap=round(o, 3), wide_in_sheet=round(a.shape[1] / HIGH, 3), wide_in_model=round(b.shape[1] / HIGH, 3), pose=v['pose'], camera=v['camera']))
    os.remove(tmp)
    stage.save(stage.sheet(tiles, 3), args[0])
    with open(args[1], 'w', encoding='utf-8') as f:
        json.dump(dict(draft=bool(mark), views=out), f)


# ---- zones: one part of the sheet and the same part of the model, same angle and same size ----
ZONE = 440                                                 # pixels: a square tile


def zone_list(folder, only=None):
    """[(name, crop, view or None, zone)] of `compare.zones`, checked."""
    spec, out = folder.data['compare'], []
    views = {v['name']: v for v in spec['views']}
    for z in spec.get('zones', []):
        v = views.get(z.get('view'))
        if 'camera' not in z and not (v and v.get('scale')):
            raise ValueError('compare.zones, %s: give a "view" that has a "scale", or a "camera" of its own' % z['name'])
        if not only or z['name'] in only:
            out.append((z['name'], z['crop'], v, z))
    return out


def straight_at(crop, scale, azimuth, height):
    """Camera without perspective that sees exactly what the crop of the drawing shows."""
    from math import cos, radians, sin
    from .mathkit import V
    x, y, w, h = crop
    ppm, a, cam = scale['ppm'], radians(azimuth), bpy.context.scene.camera
    u, z = (x + w / 2 - scale['centre']) / ppm, (scale['floor'] - y - h / 2) / ppm
    at = V(cos(a), sin(a), 0) * u + V(0, 0, z)
    cam.location = at + V(sin(a), -cos(a), 0) * 4 * height
    cam.rotation_euler = (at - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type, cam.data.ortho_scale = 'ORTHO', max(w, h) / ppm
    r = bpy.context.scene.render
    k = ZONE / max(w, h)
    r.resolution_x, r.resolution_y = max(1, round(w * k)), max(1, round(h * k))
    cam.data.sensor_fit = 'AUTO'


def zones(args):
    """args: folder with the sheet and the zones, target folder for the tiles, [names separated by commas]. The machine is the one of MECHA_DIR."""
    folder, spec = Folder(os.environ['MECHA_DIR']), Folder(args[0])
    only = args[2].split(',') if len(args) > 2 else None
    rig, poses = open_built(folder)
    stage.good(20)
    scene, H = bpy.context.scene, spec.data['height']
    cams = dict(stage.CAMS, **spec.data.get('cameras', {}))
    scene.render.film_transparent = True
    for n in ('Floor', 'Person_1m75'):
        bpy.data.objects[n].hide_render = True
    for i, (name, crop, view, z) in enumerate(zone_list(spec, only)):
        apply(rig, poses[z.get('pose') or (view or {}).get('pose', 'rest')])
        cam = scene.camera.data
        cam.type, cam.sensor_fit = 'PERSP', 'VERTICAL'
        if 'camera' in z:
            c = z['camera']
            stage.aim(cams[c] if isinstance(c, str) else c, H / 16)
        else:
            straight_at(crop, view['scale'], cams[view['camera']][0], H)
        stage.note(name, 18)
        stage.render(os.path.join(args[1], '%02d.png' % i), 100 if 'camera' not in z else round(100 * ZONE / max(scene.render.resolution_x, scene.render.resolution_y)))


def zones_sheet(args):
    """args: target picture, folders with tiles... in the order of the columns after the drawing; the machine folder is the one with the sheet."""
    folder = Folder(os.environ['MECHA_DIR'])
    src, per = stage.load(folder.path(folder.data['compare']['sheet'])), int(args[1])
    only = args[2].split(',') if args[2] else None
    tiles = []
    for i, (name, (x, y, w, h), view, z) in enumerate(zone_list(folder, only)):
        tiles.append(stage.into(src[src.shape[0] - y - h:src.shape[0] - y, x:x + w], ZONE, ZONE))
        tiles += [stage.into(stage.load(os.path.join(d, '%02d.png' % i)), ZONE, ZONE) for d in args[3:]]
    one = len(args) - 2
    blank = np.full_like(tiles[0], 0.25)
    while len(tiles) % (one * per):
        tiles.append(blank)
    stage.save(stage.sheet(tiles, one * per), args[0])
