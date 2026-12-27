#!/usr/bin/env python3
"""mechanimate: from a machine folder (mecha.json + shape.py) to a checked .glb that moves in Godot.

  forge.py doctor                       what is installed and what is missing
  forge.py new      FOLDER [--name N]   a new machine folder with an empty biped that already builds
  forge.py ref      [NAME ...]          the library in small pieces: one function, or one section of lib/README.md
  forge.py shape    FOLDER [PART ...]   an index of shape.py, or one part with everything it uses
  forge.py build    FOLDER              shape.py + mecha.json -> .blend, draft .glb   (--pictures: also stills)
  forge.py compare  FOLDER              the concept sheet beside renders; --zones does it part by part, close up
  forge.py check    FOLDER              every check; writes report.json
  forge.py film     FOLDER              videos of the clips; --sheet Walk:side:8 makes a contact sheet
  forge.py export   FOLDER              the approved .glb, only when every check passed for exactly these files
  forge.py godot    FOLDER              a Godot project with the machine; --test runs it by itself, --play opens it
  forge.py diff     OLD.glb NEW.glb     are two .glb files the same machine?

Plain Python 3.9 or later, nothing to install. lib/README.md explains the files and the clip contract."""
import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'lib'))
from mechaforge.state import VERSION, Folder, sha  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup  # noqa: E402

RUN = os.path.join(ROOT, 'lib', 'mechaforge', 'run.py')
QUIET = dict(creationflags=0x08000000) if os.name == 'nt' else {}          # no console windows
MIN_BLENDER, MIN_GODOT = (4, 4), (4, 4)
TESTED = dict(Blender='5.2', Godot='4.8')
FILM_VIEWS = 'front', 'side', 'sideR', 'q', 'feet', 'bq'          # stage.FILM


class Stop(Exception):
    """A problem that the message explains; no traceback."""


# ---- programs ----
def usual(kind):
    home, env = os.path.expanduser('~'), os.environ
    if os.name == 'nt':
        places = [env.get('ProgramFiles', ''), env.get('ProgramFiles(x86)', ''), os.path.join(env.get('LOCALAPPDATA', ''), 'Programs')]
        pat = [os.path.join(p, 'Blender Foundation', 'Blender*', 'blender.exe') for p in places if p] if kind == 'blender' else \
            [os.path.join(p, *q, 'Godot*.exe') for p in places + [home, os.path.join(home, 'Downloads'), 'C:\\'] if p for q in ((), ('Godot*',))]
    elif platform.system() == 'Darwin':
        pat = [os.path.join(p, k + '*.app', 'Contents', 'MacOS', k) for k in (kind.capitalize(),) for p in ('/Applications', os.path.join(home, 'Applications'))]
    else:
        pat = [os.path.join(p, q) for p in ('/opt', home, os.path.join(home, 'Applications'), os.path.join(home, 'Downloads'))
               for q in (('blender*/blender',) if kind == 'blender' else ('Godot*', 'Godot*/Godot*'))]
    return sorted((f for p in pat for f in glob.glob(p) if os.path.isfile(f) and os.access(f, os.X_OK)), key=lambda f: [int(n) for n in re.findall(r'\d+', os.path.basename(os.path.dirname(f)) + f)], reverse=True)


def find(kind, given=None):
    """A program from the option, then MECHA_<KIND>, then PATH, then the usual places. (path or None, where it came from)"""
    var = 'MECHA_' + kind.upper()
    for path, source in ((given, 'option --' + kind), (os.environ.get(var), var)):
        if path:
            path = os.path.expanduser(path)
            if os.path.isfile(path):
                return console(path), source
            raise Stop('%s says %s, but there is no such file.' % (source, path))
    for n in {'godot': ('godot', 'godot4')}.get(kind, (kind,)):
        if shutil.which(n):
            return shutil.which(n), 'PATH'
    if kind != 'ffmpeg':
        for path in usual(kind):
            return console(path), 'usual place'
    return None, ''


def console(path):
    """On Windows Godot prints only through its console program."""
    other = re.sub(r'(?i)(_console)?\.exe$', '_console.exe', path)
    return other if 'godot' in os.path.basename(path).lower() and os.path.isfile(other) else path


FIX = dict(blender='Install Blender 5.2 from blender.org, or give its place: --blender PATH, or the environment variable MECHA_BLENDER.',
           godot='Get Godot 4.8 (standard, not .NET) from godotengine.org, or give its place: --godot PATH, or the environment variable MECHA_GODOT.',
           ffmpeg='Install ffmpeg and put it in the PATH, or set MECHA_FFMPEG. Only `film` needs it; contact sheets work without it.')


def need(kind, given=None):
    path, _ = find(kind, given)
    if not path:
        raise Stop('%s was not found. %s' % (kind.capitalize(), FIX[kind]))
    return path


def version(path):
    try:
        t = subprocess.run([path, '-version' if 'ffmpeg' in os.path.basename(path).lower() else '--version'], capture_output=True, text=True, errors='replace', timeout=60, **QUIET).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, str(e)
    m = re.search(r'(\d+)\.(\d+)', t)
    return (int(m[1]), int(m[2])) if m else None, t.strip().splitlines()[0] if t.strip() else 'no answer'


class Blender:
    """Runs tasks of run.py, several at the same time."""
    def __init__(self, args, folder):
        self.exe, self.env = need('blender', args.blender), dict(os.environ, MECHA_DIR=folder.dir)
        self.jobs = args.jobs or max(2, min(12, (os.cpu_count() or 4) * 3 // 4))

    def all(self, tasks):
        """tasks: lists of arguments. Returns their outputs; stops at an error."""
        waiting, running, out = list(enumerate(tasks)), {}, [None] * len(tasks)
        try:
            while waiting or running:
                while waiting and len(running) < self.jobs:
                    i, t = waiting.pop(0)
                    log = tempfile.TemporaryFile('w+', encoding='utf-8', errors='replace')
                    running[i] = log, subprocess.Popen([self.exe, '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '--python', RUN, '--', *t],
                                                       stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=self.env, **QUIET)
                for i, (log, p) in list(running.items()):
                    if p.poll() is not None:
                        log.seek(0)
                        out[i] = log.read()
                        log.close()
                        del running[i]
                        if p.returncode:
                            raise Stop('Blender stopped in "%s":\n%s' % (' '.join(tasks[i]), trouble(out[i])))
                time.sleep(0.05)
        finally:
            for log, p in running.values():
                p.kill()
                p.wait()
                log.close()
        return out

    def one(self, *task):
        return self.all([list(task)])[0]


def trouble(text):
    """The end of a traceback, which names the line of shape.py."""
    at = text.rfind('Traceback')
    return '\n'.join((text[at:] if at >= 0 else text).strip().splitlines()[-25:])


# ---- commands ----
def open_folder(args):
    p = os.path.abspath(args.folder)
    for n in ('mecha.json', 'shape.py'):
        if not os.path.isfile(os.path.join(p, n)):
            raise Stop('%s has no %s. A machine folder is made with: forge.py new FOLDER' % (p, n))
    try:
        f = Folder(p)
    except (ValueError, KeyError) as e:
        raise Stop('mecha.json cannot be read: %s' % e)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', f.name):
        raise Stop('name in mecha.json may have only letters, digits, - and _')
    os.makedirs(f.path('renders'), exist_ok=True)
    return f


def doctor(args):
    bad = 0
    print('mechanimate %s, Python %s' % (VERSION, platform.python_version()))
    if sys.version_info < (3, 9):
        bad += 1
        print('  MISSING  Python 3.9 or later')
    for kind, least, must in (('blender', MIN_BLENDER, 'needed to build, check and film'), ('godot', MIN_GODOT, 'needed only for the command godot'), ('ffmpeg', (0, 0), 'needed only for videos')):
        try:
            path, source = find(kind, getattr(args, kind, None))
        except Stop as e:
            path, source = None, str(e)
        if not path:
            bad += 1
            print('  MISSING  %s (%s). %s%s' % (kind.capitalize(), must, source + ' ' if source else '', FIX[kind]))
            continue
        v, text = version(path)
        if v is None or v < least:
            bad += 1
            print('  TOO OLD  %s: %s at %s; %d.%d or later is needed. %s' % (kind.capitalize(), text, path, *least, FIX[kind]))
            continue
        want = TESTED.get(kind.capitalize())
        print('  ok       %s  (%s, from %s)%s' % (text[:60], path, source, '' if not want or '%d.%d' % v == want else '  NOTE: tested with %s only' % want))
        if kind == 'blender':
            t = subprocess.run([path, '-b', '--factory-startup', '--python-exit-code', '1', '--python-expr', 'import numpy, bpy; bpy.ops.export_scene.gltf.get_rna_type(); print("PARTS OK")'],
                               capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL, **QUIET).stdout
            ok = 'PARTS OK' in t
            bad += not ok
            print('  ok       Blender has numpy and the glTF exporter' if ok else '  MISSING  numpy or the glTF exporter inside Blender. Use the build from blender.org; some Linux packages leave them out.')
    files = ['lib/mechaforge/run.py', 'templates/machine/mecha.json', 'templates/godot/project.godot', 'LICENSE-THIRD-PARTY']
    lost = [f for f in files if not os.path.isfile(os.path.join(ROOT, *f.split('/')))]
    bad += len(lost)
    print('  ok       the files of the plugin' if not lost else '  MISSING  files of the plugin: %s. Install it again.' % ', '.join(lost))
    print('Everything is ready.' if not bad else '%d things to fix.' % bad)
    return 1 if bad else 0


def new(args):
    p = os.path.abspath(args.folder)
    if os.path.exists(p) and os.listdir(p):
        raise Stop('%s is not empty; nothing was written.' % p)
    name = args.name or os.path.basename(p)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', name):
        raise Stop('"%s" cannot be a name: use letters, digits, - and _ (option --name)' % name)
    shutil.copytree(os.path.join(ROOT, 'templates', 'machine'), p, dirs_exist_ok=True)
    for n in ('mecha.json', 'notes.md'):
        f = os.path.join(p, n)
        t = open(f, encoding='utf-8').read().replace('new-machine', name)
        if n == 'mecha.json':
            t = re.sub(r'"plugin": *"[^"]*"', '"plugin": "%s"' % VERSION, t)
        with open(f, 'w', encoding='utf-8', newline='\n') as out:
            out.write(t)
    print('NEW %s: change mecha.json (measurements, posture) and shape.py (shapes), then: forge.py build "%s"' % (name, p))


def build(args):
    f = open_folder(args)
    b, t0 = Blender(args, f), time.time()
    if not args.only_pictures:
        if args.from_blend and args.discard_edit:
            raise Stop('--from-blend keeps the edited .blend and --discard-edit replaces it: choose one.')
        if args.from_blend and not os.path.isfile(f.blend):
            raise Stop('there is no %s to export from.' % f.blend)
        if f.edited_by_hand() and not args.from_blend:
            if not args.discard_edit:
                raise Stop('%s was edited by hand (or was not made by this command); building again would lose that.\n'
                           '  Keep the edit:    forge.py build FOLDER --from-blend     exports the edited .blend as it is\n'
                           '  Give it up:       forge.py build FOLDER --discard-edit   sets it aside as a numbered copy and builds from shape.py' % os.path.basename(f.blend))
            n = 1
            while os.path.exists(f.path('%s.edited-%d.blend' % (f.name, n))):
                n += 1
            os.replace(f.blend, f.path('%s.edited-%d.blend' % (f.name, n)))
            print('SET ASIDE the edited .blend as %s.edited-%d.blend' % (f.name, n))
        for line in b.one('build', *(['--from-blend'] if args.from_blend else [])).splitlines():
            if line.startswith(('MODEL', 'BUILT', 'NOTE')):
                print(line)
        print('DRAFT %s  (not approved: run check, then export)' % f.draft)
    if args.pictures is not None or args.only_pictures:
        items = args.pictures or ['rest:front', 'rest:q', 'rest:side', 'rest:bq']
        b.all([['stills', *items[i::4], '--out', f.path('renders'), '--pct', str(args.pct)] for i in range(min(4, len(items)))])
        print('PICTURES', *(f.path('renders', i.replace(':', '-') + '.png') for i in items), sep='\n  ')
    print('%.0f s' % (time.time() - t0))


def built(f):
    """Stop unless the files are the ones that the last build wrote."""
    if any('run build' in d for d in f.doubts()):
        raise Stop('\n'.join(f.doubts()))


def share(c):
    """How much of its limit a measured check uses; 1 is the limit."""
    return c['value'] / (c['limit'] or 1) if c['unit'] else 0


def table(lines):
    """One line for each kind of check, with its worst case."""
    kinds = {}
    for c in lines:
        kinds.setdefault(c['check'], []).append(c)
    out = []
    for k, cs in kinds.items():
        w = max(cs, key=lambda c: (not c['ok'], share(c)))
        out.append('%-6s %-20s %4d  %s' % ('ok' if all(c['ok'] for c in cs) else 'FAIL', k, len(cs), 'worst %g of %g %s: %s %s' % (w['value'], w['limit'], w['unit'], w['where'], '(%s)' % w['at'] if w['at'] else '') if w['unit'] else ''))
    return out


def failures(fails, most=8):
    """The worst case of each place that fails; the same place in other poses and frames is only counted."""
    kinds = {}
    for c in fails:
        kinds.setdefault(c['check'], {}).setdefault(c['where'], []).append(c)
    out = []
    for k, places in kinds.items():
        order = sorted(places.values(), key=lambda cs: -max(map(share, cs)))
        for cs in order[:most]:
            w = max(cs, key=share)
            at = list(dict.fromkeys(c['at'].split(',')[0] for c in cs if c is not w and c['at']))
            out.append('FAIL  %s: %s%s' % (k, w['message'], '  [the worst of %d here; also %s%s]' % (len(cs), ', '.join(at[:4]) or 'the same', ' ...' if len(at) > 4 else '') if len(cs) > 1 else ''))
        if order[most:]:
            out.append('FAIL  %s, %d places more: %s' % (k, len(order) - most, '; '.join(cs[0]['where'] for cs in order[most:])))
    return out


def close(lines, near=0.9):
    """What passes with less than a tenth of its limit to spare: the next change may break it."""
    kinds = {}
    for c in lines:
        if c['ok'] and not c.get('accepted') and c['unit'] and c['limit'] and share(c) >= near:
            kinds.setdefault(c['check'], []).append(c)
    out = []
    for k, cs in kinds.items():
        w = max(cs, key=share)
        out.append('CLOSE %s: %g of %g %s, %s%s%s' % (k, w['value'], w['limit'], w['unit'], w['where'], ' (%s)' % w['at'] if w['at'] else '', ', and %d more' % (len(cs) - 1) if cs[1:] else ''))
    return out


def check(args):
    f, t0 = open_folder(args), time.time()
    built(f)
    from mechaforge import contract
    tasks = ['static', 'poses', 'glb', 'Walk', 'Idle,Stop_L', 'Stop_R,Start_L', 'Start_R,Turn_L90', 'Turn_R90,TurnWalk_L90', 'Turn_L180,TurnWalk_R90', 'Turn_R180', 'TurnWalk_L180', 'TurnWalk_R180']
    if args.only:
        wrong = [t for t in args.only.split(',') if t not in ('static', 'poses', 'glb') and t not in contract.CLIPS]
        if wrong:
            raise Stop('--only does not know %s: use static, poses, glb or the name of a clip' % ', '.join(wrong))
        tasks = args.only.split(',')
    was = f.report()['build']
    lines, info = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        files = [os.path.join(tmp, '%d.json' % i) for i in range(len(tasks))]
        Blender(args, f).all([['check', t, p] for t, p in zip(tasks, files)])
        for p in files:
            with open(p, encoding='utf-8') as h:
                r = json.load(h)
            lines += r['checks']
            info.update(r['clips'])
    fails = [c for c in lines if not c['ok']]
    r = f.report()
    r['check'] = dict(sources=was['sources'], blend=was['blend'], draft=was['draft'], complete=not args.only, seconds=round(time.time() - t0, 1),
                      failures=['%s: %s' % (c['check'], c['message']) for c in fails], checks=lines, clips=info)
    f.save(r)
    with open(f.path('check.txt'), 'w', encoding='utf-8', newline='\n') as h:
        h.write('\n'.join(table(lines) + ['FAIL  %s: %s' % (c['check'], c['message']) for c in fails]) + '\n')
    print('\n'.join(failures(fails) + close(lines)) or 'nothing fails and nothing is near its limit')
    for c in lines:
        if c.get('accepted'):
            print('ACCEPTED %s, %s: %s. %s' % (c['check'], c['where'], c['message'].split('. Move one')[0], c['accepted']))
    print('%s: %d of %d checks pass, %.0f s%s. Every check: %s' % ('PASS' if not fails else 'FAILED', len(lines) - len(fails), len(lines), time.time() - t0, ' (only a part: export needs all)' if args.only else '', f.path('check.txt')))
    return 1 if fails else 0


def compare(args):
    f = open_folder(args)
    built(f)
    c = f.data.get('compare') or {}
    if not c.get('views'):
        raise Stop('mecha.json has no compare.views. Give the sheet, and for each view: name, crop [x, y, width, height], pose, camera.')
    if not os.path.isfile(f.path(c['sheet'])):
        raise Stop('there is no sheet at %s' % f.path(c['sheet']))
    if args.zones is not None:
        return zones(args, f, c)
    out = f.path('renders', 'compare.png')
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, 'n.json')
        Blender(args, f).one('compare', out, p, *([args.only] if args.only else []))
        with open(p, encoding='utf-8') as h:
            r = json.load(h)
    rep = f.report()
    rep['compare'] = r
    f.save(rep)
    for v in r['views']:
        print('%-24s overlap %.2f   width/height: sheet %.2f, model %.2f' % (v['view'], v['overlap'], v['wide_in_sheet'], v['wide_in_model']))
    print('The overlap is a hint: perspective, pose and drawing errors of the sheet lower it. Look at the picture.\n' + out)


def zones(args, f, c):
    """Part by part: the drawing, [another build], the model, from the same angle and in the same size."""
    names = [z['name'] for z in c.get('zones', [])]
    if not names:
        raise Stop('mecha.json has no compare.zones: a list of name, view, crop [x, y, width, height]; the view needs scale {ppm, floor, centre}. See lib/README.md.')
    lost = [n for n in args.zones if n not in names]
    if lost:
        raise Stop('no zone %s; there are: %s' % (', '.join(lost), ', '.join(names)))
    pick = [n for n in names if not args.zones or n in args.zones]
    others = [open_folder(argparse.Namespace(folder=p)) for p in args.beside or []]
    out = f.path('renders', 'zones.png')
    with tempfile.TemporaryDirectory() as tmp:
        dirs = []
        for k, g in enumerate(others + [f]):
            if not os.path.isfile(g.blend):                      # an older state may be out of date; it only has to exist
                raise Stop('there is no %s: build that folder first' % g.blend)
            b, n = Blender(args, g), min(3, len(pick))
            parts = [pick[i::n] for i in range(n)]
            for i in range(n):
                os.makedirs(os.path.join(tmp, '%d-%d' % (k, i)))
            b.all([['zones', f.dir, os.path.join(tmp, '%d-%d' % (k, i)), ','.join(p)] for i, p in enumerate(parts)])
            d = os.path.join(tmp, str(k))
            os.makedirs(d)
            for i, p in enumerate(parts):
                for j, name in enumerate(p):
                    os.replace(os.path.join(tmp, '%d-%d' % (k, i), '%02d.png' % j), os.path.join(d, '%02d.png' % pick.index(name)))
            dirs.append(d)
        Blender(args, f).one('zones_sheet', out, str(args.across), ','.join(pick), *dirs)
    print('Each group: the drawing, %sthe model.\n%s' % ('the other build, ' * len(others), out))
    print('Write a verdict for every zone in notes.md. The look is not finished while one of them has a difference of high importance:\n\n| Zone | What differs from the drawing | Importance | Decision |\n|---|---|---|---|')
    print('\n'.join('| %s | | | |' % n for n in pick))


def film(args):
    f, t0 = open_folder(args), time.time()
    built(f)
    b = Blender(args, f)
    from mechaforge import contract
    if args.sheet:
        for row in args.sheet.split(','):
            p = row.split(':')
            if len(p) != 3 or p[0] not in contract.CLIPS or p[1] not in FILM_VIEWS or not p[2].isdigit() or int(p[2]) < 2:
                raise Stop('--sheet wants clip:view:pictures, for example Walk:side:8. Views: ' + ', '.join(FILM_VIEWS))
        out = f.path('renders', (args.out or 'sheet') + '.png')
        b.one('sheet', args.sheet, out)
        print(out, '%.0f s' % (time.time() - t0))
        return
    ff = need('ffmpeg')
    kinds = ('walk', 'moves') if args.what == 'all' else (args.what,)
    n = args.jobs or min(b.jobs, 6)                              # the graphics card is the limit
    with tempfile.TemporaryDirectory() as tmp:
        b.all([['film', k, str(i), str(n), tmp] for k in kinds for i in range(n)])
        for k in kinds:
            views = list(dict.fromkeys(re.match(k + r'_(\w+)_\d+\.png', x)[1] for x in sorted(os.listdir(tmp)) if x.startswith(k + '_')))
            src = [a for v in views for a in (['-stream_loop', '4'] if k == 'walk' else []) + ['-framerate', '%.4f' % (contract.FPS * contract.stride(f.data).tempo), '-i', os.path.join(tmp, '%s_%s_%%04d.png' % (k, v))]]
            out = f.path('renders', k + '.mp4')
            p = subprocess.run([ff, '-v', 'error', '-y', *src, '-filter_complex', 'hstack=inputs=%d' % len(views), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out],
                               capture_output=True, text=True, errors='replace', **QUIET)
            if p.returncode:
                raise Stop('ffmpeg: ' + p.stderr[-800:])
            print('VIDEO', out)
    print('%.0f s' % (time.time() - t0))


def export(args):
    f = open_folder(args)
    d = f.doubts()
    if d:
        raise Stop('NOT EXPORTED. ' + '\n  '.join(d[:6] + ['and %d more, in check.txt' % (len(d) - 6)] * (len(d) > 6)) + '\nThe draft for trials is %s' % f.draft)
    shutil.copyfile(f.draft, f.glb)
    r = f.report()
    r['export'] = dict(sources=r['build']['sources'], glb=sha(f.glb), bytes=os.path.getsize(f.glb))
    f.save(r)
    print('EXPORTED %s  (%.1f MB, all %d checks passed)' % (f.glb, os.path.getsize(f.glb) / 1e6, len(r['check']['checks'])))


def godot(args):
    from mechaforge import godot as g
    f = open_folder(args)
    return g.main(args, f, need('godot', args.godot), find('ffmpeg')[0], os.path.join(ROOT, 'templates', 'godot'), Stop, QUIET)


def diff(args):
    from mechaforge import glb
    return glb.main([args.old, args.new, '--vertex', args.vertex, '--clip', args.clip])


def ref(args):
    look(lookup.ref, ROOT, args.names)


def shape(args):
    if not os.path.isfile(os.path.join(args.folder, 'shape.py')):
        raise Stop('%s has no shape.py' % os.path.abspath(args.folder))
    look(lookup.shape, args.folder, args.parts)


def look(fn, *what):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')                               # the README has signs that a Windows console page lacks
    try:
        print('\n'.join(fn(*what)))
    except lookup.Unknown as e:
        raise Stop(str(e))


def main():
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument('--version', action='version', version=VERSION)
    sub = top.add_subparsers(dest='command', required=True, metavar='command')

    def command(fn, *options, folder=True):
        p = sub.add_parser(fn.__name__, help=argparse.SUPPRESS)
        if folder:
            p.add_argument('folder', help='machine folder')
        p.add_argument('--blender', help='path of Blender (or MECHA_BLENDER)')
        p.add_argument('--jobs', type=int, help='programs at the same time')
        for names, kw in options:
            p.add_argument(*names.split(), **kw)
        p.set_defaults(run=fn)
    god = ('--godot', dict(help='path of Godot (or MECHA_GODOT)'))
    yes = dict(action='store_true')
    command(doctor, god, folder=False)
    command(new, ('--name', dict(help='name of the machine; otherwise the name of the folder')))
    command(ref, ('names', dict(nargs='*', help='functions, or titles of sections of lib/README.md')), folder=False)
    command(shape, ('parts', dict(nargs='*', help='names of parts')))
    command(build, ('--from-blend', dict(yes, help='export the .blend that was edited by hand')), ('--discard-edit', dict(yes, help='set a hand-edited .blend aside and build again')),
            ('--pictures', dict(nargs='*', metavar='POSE:CAMERA', help='stills into renders/')), ('--only-pictures', dict(yes, help='do not build')), ('--pct', dict(type=int, default=60, help='size of the stills')))
    command(compare, ('--only', dict(help='names of views, separated by commas')), ('--zones', dict(nargs='*', metavar='ZONE', help='part by part, close up: all of compare.zones, or the ones named')),
            ('--beside', dict(nargs='*', metavar='FOLDER', help='with --zones: other machine folders in between, for example the state before')), ('--across', dict(type=int, default=2, help='with --zones: zones per row')))
    command(check, ('--only', dict(help='static, poses, glb or clips, separated by commas; not enough for export')))
    command(film, ('what', dict(nargs='?', choices=('walk', 'moves', 'all'), default='all')), ('--sheet', dict(help='clip:view:pictures,... instead of videos')), ('--out', dict(help='name of the sheet')))
    command(export)
    command(godot, god, ('--project', dict(help='folder of the Godot project; otherwise godot/ in the machine folder')), ('--draft', dict(yes, help='use the draft .glb')), ('--test', dict(yes, help='run the tests')),
            ('--only', dict(help='parts of the tests, separated by commas')), ('--refresh', dict(yes, help='put back the files of the template')), ('--play', dict(yes, help='open the game')))
    command(diff, ('old', {}), ('new', {}), ('--vertex', dict(type=float, default=1e-4, help='metres')), ('--clip', dict(type=float, default=1e-4, help='metres')), folder=False)
    args = top.parse_args()
    try:
        return args.run(args) or 0
    except Stop as e:
        print(e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
