#!/usr/bin/env python3
"""Look at a concept sheet closely and measure it. Blender reads the picture; nothing else has to be installed.

  sheet.py look    IMAGE --out PNG [--crop X,Y,W,H] [--grid 100]      the picture, or a piece of it enlarged, with a numbered pixel grid
  sheet.py measure IMAGE --height 16 --view front:X,Y,W,H [--view side:X,Y,W,H ...] [--out PNG]
                                                                      outline of every view: pixels per metre, and widths at the same heights

X and Y count from the upper left corner of the whole picture, also in an enlarged piece, exactly as `compare.views` of mecha.json wants them.
`measure` needs views on a plain background; look at the picture that it writes before trusting the numbers."""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STEPS = 20                              # heights at which `measure` gives the width
DIGITS = '757 26227 71747 71717 55711 74717 74757 71122 75757 75717'.split()          # 3 x 5 dots, one number per row
DIGITS[0] = '75557'


def numbers(text, size):
    parts = text.split(',')
    if len(parts) != 4 or not all(p.strip().isdigit() for p in parts):
        raise argparse.ArgumentTypeError('%s is not X,Y,W,H in pixels' % text)
    x, y, w, h = map(int, parts)
    if size and (x + w > size[0] or y + h > size[1]) or w < 8 or h < 8:
        raise ValueError('%s does not fit in the picture of %d x %d' % (text, *size))
    return x, y, w, h


# ---- inside Blender ----
def inside(job):
    os.environ['MECHA_DIR'] = os.path.join(ROOT, 'templates', 'machine')            # the library always works on a machine; this one is not used
    sys.path.insert(0, os.path.join(ROOT, 'lib'))
    import numpy as np
    from mechaforge import stage
    from mechaforge.compare import outline
    src = stage.load(job['image'])[::-1]                                            # rows from the top
    size = src.shape[1], src.shape[0]
    out = dict(size=size)

    def write(a, x, y, n, dots, colour):
        for ch in str(n):
            for r, row in enumerate(DIGITS[int(ch)]):
                for c in range(3):
                    if int(row) >> (2 - c) & 1:
                        a[y + r * dots:y + (r + 1) * dots, x + c * dots:x + (c + 1) * dots, :3] = colour
            x += 4 * dots

    if job['do'] == 'look':
        x, y, w, h = numbers(job['crop'], size) if job['crop'] else (0, 0, *size)
        k = min(4.0, 1500 / max(w, h)) if job['crop'] else min(1.0, 2000 / max(w, h))
        a = stage.resize(src[y:y + h, x:x + w][::-1], round(w * k), round(h * k))[::-1].copy()
        al = a[..., 3:].copy()
        a[..., :3], a[..., 3] = a[..., :3] * al + 0.8 * (1 - al), 1
        g = job['grid'] or next(s for s in (5, 10, 20, 25, 50, 100, 200, 500, 1000) if max(w, h) / s <= 14)
        pad = 44                                                                    # margin with the numbers
        b = np.ones((a.shape[0] + pad, a.shape[1] + pad, 4), np.float32)
        for n in range(-(-x // g) * g, x + w, g):
            c = min(a.shape[1] - 1, round((n - x) * k))
            a[:, c, :3] = a[:, c, :3] * 0.45 + np.array((0.9, 0.0, 0.5)) * 0.55
            write(b, min(pad + c, b.shape[1] - 34), 24, n, 2, 0)
        for n in range(-(-y // g) * g, y + h, g):
            r = min(a.shape[0] - 1, round((n - y) * k))
            a[r, :, :3] = a[r, :, :3] * 0.45 + np.array((0.9, 0.0, 0.5)) * 0.55
            write(b, 6, min(pad + r, b.shape[0] - 12), n, 2, 0)
        b[pad:, pad:] = a
        stage.save(b[::-1], job['out'])
        out.update(grid=g, scale=k)
    else:
        rows, tiles = [], []
        for name, crop in job['views']:
            x, y, w, h = numbers(crop, size)
            k = min(1.0, 600 / h)
            a = stage.resize(src[y:y + h, x:x + w][::-1], max(1, round(w * k)), max(1, round(h * k)))[::-1].copy()
            m = outline(a[..., :3])
            if m.sum() < 50:
                rows.append(dict(view=name, error='no machine found: the background is not plain, or the crop is empty'))
                continue
            ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
            top, low, left, right = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
            tall = low - top
            ppm = tall / k / job['height']
            line = []
            for i in range(STEPS):                                                  # from the top down, in the middle of each step
                c = np.nonzero(m[min(low - 1, int(top + (i + 0.5) * tall / STEPS))])[0]
                line.append(round(float(c[-1] + 1 - c[0]) / k / ppm, 2) if len(c) else 0.0)
            rows.append(dict(view=name, box=[round(float(v)) for v in (x + left / k, y + top / k, (right - left) / k, tall / k)], ppm=round(ppm, 2), wide=round(float(right - left) / k / ppm, 2), widths=line,
                             cut=[s for s, on in (('left', left == 0), ('right', right == m.shape[1]), ('top', top == 0), ('bottom', low == m.shape[0])) if on]))
            a[..., 3] = 1
            a[~m, :3] = a[~m, :3] * 0.35 + 0.65 * np.array((1, 0.85, 0.9))
            for i in range(0, STEPS + 1, 2):
                a[min(low - 1, int(top + i * tall / STEPS)), :, :3] = (0.9, 0, 0.5)
            t = np.ones((720, max(60, round((right - left) * 660 / tall)) + 40, 4), np.float32)
            t[:, :] = (1, 0.95, 0.97, 1)
            p = stage.resize(a[top:low, left:right][::-1], t.shape[1] - 40, 660)[::-1]
            t[30:690, 20:-20] = p
            tiles.append(t)
        out['views'] = rows
        if job['out'] and tiles:
            stage.save(np.concatenate(tiles, 1)[::-1], job['out'])
    with open(job['answer'], 'w', encoding='utf-8') as f:
        json.dump(out, f)


# ---- outside ----
def main():
    import forge
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument('do', choices=('look', 'measure'))
    top.add_argument('image')
    top.add_argument('--out', help='picture to write')
    top.add_argument('--crop', help='X,Y,W,H in pixels of the whole picture')
    top.add_argument('--grid', type=int, help='pixels between lines')
    top.add_argument('--height', type=float, help='height of the machine in metres, top of the outline to the floor')
    top.add_argument('--view', action='append', default=[], help='NAME:X,Y,W,H; can be repeated')
    top.add_argument('--blender', help='path of Blender (or MECHA_BLENDER)')
    a = top.parse_args()
    if not os.path.isfile(a.image):
        raise forge.Stop('there is no picture at %s' % a.image)
    if a.do == 'look' and not a.out:
        raise forge.Stop('look needs --out, the picture to write')
    if a.do == 'measure' and not (a.height and a.view and all(':' in v for v in a.view)):
        raise forge.Stop('measure needs --height METRES and at least one --view NAME:X,Y,W,H')
    if a.out and os.path.abspath(a.out) == os.path.abspath(a.image):
        raise forge.Stop('--out is the sheet itself; choose another file')
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ans = os.path.join(tmp, 'a.json')
        job = dict(do=a.do, image=os.path.abspath(a.image), out=a.out and os.path.abspath(a.out), crop=a.crop, grid=a.grid, height=a.height, views=[v.split(':', 1) for v in a.view], answer=ans)
        p = subprocess.run([forge.need('blender', a.blender), '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--', json.dumps(job)],
                           capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL, **forge.QUIET)
        if p.returncode or not os.path.isfile(ans):
            raise forge.Stop(forge.trouble(p.stdout + p.stderr))
        with open(ans, encoding='utf-8') as f:
            r = json.load(f)
    print('picture %d x %d pixels' % tuple(r['size']))
    if a.do == 'look':
        print('grid of %d pixels, enlarged %.2f times: %s' % (r['grid'], r['scale'], a.out))
        return
    good = [v for v in r['views'] if 'error' not in v]
    for v in r['views']:
        print('%-10s %s' % (v['view'], v.get('error') or 'outline x %d, y %d, %d x %d   %.2f pixels per metre   %.2f m wide%s' % (
            *v['box'], v['ppm'], v['wide'], '   CUT at the %s: enlarge the crop' % ', '.join(v['cut']) if v['cut'] else '')))
    if good:
        print('\nwidth in metres, arms and everything else included\nheight  ' + ''.join('%10s' % v['view'][:9] for v in good))
        for i in range(STEPS):
            print('%6.2f  ' % (a.height * (1 - (i + 0.5) / STEPS)) + ''.join('%10.2f' % v['widths'][i] for v in good))
        print('\nHeights are shares of each outline: if one view shows antennas or a raised part that another lacks, their scales differ.' + ('\n' + a.out if a.out else ''))


if __name__ == '__main__':
    if '--' in sys.argv and 'bpy' in sys.modules:
        inside(json.loads(sys.argv[sys.argv.index('--') + 1]))
    else:
        sys.path.insert(0, HERE)
        import forge
        try:
            main()
        except forge.Stop as e:
            print(e, file=sys.stderr)
            sys.exit(1)
