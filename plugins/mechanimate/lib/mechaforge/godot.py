"""The Godot project of a machine: copies the template, the .glb and its data, imports it, and runs the tests side by side. Plain Python."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from . import contract
from .state import sha

# scene, window size (None: no window, measuring needs no picture), part, frames per second of the fixed clock. The slow ones first.
# The 144 fps parts show the moments between physics steps, as a fast monitor does.
PARTS = [('route', '1280x720', 'video', 60), ('moves', '1280x720', 'film', 60), ('moves', '960x720', 'stills', 60), ('moves', None, 'feel', 60), ('moves', None, 'arcs', 60)] + \
        [('moves', None, p + '144', 144) for p in ('feel', 'arcs', 'stops', 'changes', 'minds', 'turns', 'taps', 'starts')] + \
        [('moves', None, p, 60) for p in ('stops', 'changes', 'minds', 'turns', 'taps', 'starts')] + [('route', '960x540', 'perf', None)]


def data(folder, path):
    """What the game needs to know, from mecha.json. Without godot.radius, the average reach of the feet in Walk."""
    d, g = folder.data, folder.data.get('godot', {})
    radius = g.get('radius') or round(folder.report()['check']['clips']['Walk']['feet_reach_m'][0] * 1.03, 1)
    s = contract.stride(d)
    return dict(name=folder.name, contact=s.contact, tempo=round(s.tempo, 4), knee=d.get('knee', 'front'), path=path, height=d['height'], crown=d['crown'], heel=round(d['foot']['heel'] * d['height'] / d['authored_height'], 4), radius=radius,
                back=g.get('back_parts', []), back_name=g.get('back_name', 'back parts'), tuning=g.get('tuning', {}))


def put(template, project, refresh):
    """Copies the template. Files that were changed in the project stay; with refresh they are set aside as a numbered copy first."""
    kept, aside = [], []
    for at, _, files in os.walk(template):
        for n in files:
            a = os.path.join(at, n)
            b = os.path.join(project, os.path.relpath(a, template))
            if os.path.exists(b):
                if sha(a) == sha(b):
                    continue
                if not refresh:
                    kept.append(os.path.relpath(b, project))
                    continue
                i = 1
                while os.path.exists('%s.mine-%d' % (b, i)):                          # an ending that Godot does not load
                    i += 1
                os.replace(b, '%s.mine-%d' % (b, i))
                aside.append('%s.mine-%d' % (os.path.relpath(b, project), i))
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copyfile(a, b)
    return kept, aside


MARK = 'made by mechanimate'
OLD_MARK = 'made by mecha-forge'                               # launchers from before the plugin was renamed


def launcher(folder, exe, project):
    """A file to double-click beside the machine. One that somebody else wrote stays."""
    exe = re.sub('_console', '', exe)
    try:
        at = os.path.relpath(project, folder.dir)
    except ValueError:                                                              # another drive
        at = project
    if os.name == 'nt':
        name, there = 'play.cmd', at.replace('%', '%%')
        text = '@echo off\nrem %s; written again by each: forge.py godot\nchcp 65001 >nul\nstart "" "%s" --path "%s" %%*\n' % (MARK, exe.replace('%', '%%'), there if os.path.isabs(at) else '%~dp0' + there)
    else:
        name = 'play.command' if sys.platform == 'darwin' else 'play.sh'
        text = '#!/bin/sh\n# %s; written again by each: forge.py godot\ncd "$(dirname "$0")" && exec %s --path %s "$@"\n' % (MARK, shlex.quote(exe), shlex.quote(at))
    path = folder.path(name)
    if os.path.exists(path):
        with open(path, encoding='utf-8', errors='replace') as f:
            text_there = f.read()
            if MARK not in text_there and OLD_MARK not in text_there:
                print('KEPT your own %s' % name)
                return
    with open(path, 'w', encoding='utf-8', newline='\r\n' if os.name == 'nt' else '\n') as f:
        f.write(text)
    if os.name != 'nt':
        os.chmod(path, 0o755)
    print('DOUBLE-CLICK TO PLAY %s' % path)


def before(here):
    """The .glb of the machine that the project had until now, from its machine.json."""
    try:
        with open(os.path.join(here, 'machine.json'), encoding='utf-8') as f:
            at = json.load(f)['path']
    except (OSError, ValueError, KeyError):
        return None
    return at.rsplit('/', 1)[1] if at.startswith('res://machine/') else None


def main(args, folder, exe, ffmpeg, template, Stop, quiet):
    project, t0 = os.path.abspath(args.project or folder.path('godot')), time.time()
    if os.path.isdir(project) and os.listdir(project) and not os.path.isfile(os.path.join(project, 'machine', 'machine.json')):
        raise Stop('%s is not empty and is not a project of this command; nothing was written.' % project)
    if args.draft:
        source = folder.draft
        if not os.path.isfile(source):
            raise Stop('there is no draft: run build')
    else:
        source, why = folder.glb, folder.doubts()
        if why or not os.path.isfile(source) or sha(source) != folder.report()['build']['draft']:
            raise Stop('The approved .glb is missing or old. ' + '\n  '.join(why[:6] or ['run export']) + '\nFor a trial use --draft.')
    if not folder.data.get('godot', {}).get('radius') and 'Walk' not in folder.report().get('check', {}).get('clips', {}):
        raise Stop('mecha.json has no godot.radius, and no check has measured the Walk yet: run check first.')
    kept, aside = put(template, project, args.refresh)
    if kept:
        print('KEPT your version of %s (--refresh puts back the one of the plugin)' % ', '.join(kept))
    if aside:
        print('SET ASIDE your changes as %s' % ', '.join(aside))
    here = os.path.join(project, 'machine')
    old = before(here)
    if old and old != folder.name + '.glb' and os.path.isfile(os.path.join(here, old)):  # only the machine that this command put there; other models are the user's
        os.remove(os.path.join(here, old))
    os.makedirs(here, exist_ok=True)
    shutil.copyfile(source, os.path.join(here, folder.name + '.glb'))
    info = dict(data(folder, 'res://machine/%s.glb' % folder.name), draft=args.draft)
    with open(os.path.join(here, 'machine.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(info, f, indent=1)
    p = subprocess.run([exe, '--headless', '--path', project, '--import'], capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL, **quiet)
    said = p.stdout + p.stderr
    if p.returncode or 'SCRIPT ERROR' in said or 'Parse Error' in said:
        raise Stop('Godot could not import the project:\n' + '\n'.join(said.strip().splitlines()[-30:]))
    print('PROJECT %s  (%s, radius %.1f m, heel %.2f m)' % (project, 'DRAFT' if args.draft else 'approved', info['radius'], info['heel']))
    launcher(folder, exe, project)
    bad = 0
    if args.test:
        bad = test(args, folder, project, exe, ffmpeg, Stop, quiet)
        print('%.0f s' % (time.time() - t0))
    if args.play:
        subprocess.Popen([re.sub('_console', '', exe), '--path', project], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 1 if bad else 0


LOOK = ['01-front', '02-human', '04-walk', '05-passage'] + ['walk-%d' % i for i in (0, 3, 6, 9)] + ['about-%d' % i for i in range(0, 16, 2)] + ['about-fast-%d' % i for i in (1, 5, 9, 13)]


def look(out, ffmpeg, quiet):
    """One sheet of the pictures that matter: scale, walk, an about-turn at each speed."""
    names = [os.path.join(out, n + '.png') for n in LOOK]
    names = [n for n in names if os.path.isfile(n)]
    if not names:
        return
    sheet, n = os.path.join(out, 'look.png'), len(names)
    parts = ''.join('[%d:v]scale=320:200:force_original_aspect_ratio=decrease,pad=320:200:-1:-1,setsar=1,format=rgb24[p%d];' % (i, i) for i in range(n))
    p = subprocess.run([ffmpeg, '-v', 'error', '-y', *[a for x in names for a in ('-i', x)], '-filter_complex', parts + ''.join('[p%d]' % i for i in range(n)) + 'concat=n=%d,tile=4x%d' % (n, -(-n // 4)), '-frames:v', '1', sheet], **quiet)
    if not p.returncode:
        print('LOOK %s  (scale, walk, about-turn, fast about-turn)' % sheet)


def test(args, folder, project, exe, ffmpeg, Stop, quiet):
    out = os.path.join(project, 'tests', 'output')
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, '.gdignore'), 'w').close()
    names = [p[2] for p in PARTS]
    if args.only and set(args.only.split(',')) - set(names):
        raise Stop('--only knows: ' + ', '.join(names))
    waiting = [p for p in PARTS if not args.only or p[2] in args.only.split(',')]
    jobs, running, results = args.jobs or max(4, min(20, (os.cpu_count() or 4) * 5 // 4)), [], {}
    room, said = [], []
    for scene, size, part, fps in waiting:                    # old frames
        shutil.rmtree(os.path.join(out, 'frames-' + ('route' if scene == 'route' else part)), ignore_errors=True)
    try:
        while waiting or running:
            while waiting and len(running) < jobs and (waiting[0][2] != 'perf' or not running):        # the frame rate is measured alone
                scene, size, part, fps = waiting.pop(0)
                log = tempfile.TemporaryFile('w+', encoding='utf-8', errors='replace')
                cmd = [exe, '--path', project] + (['--windowed', '--resolution', size] if size else ['--headless']) + (['--fixed-fps', str(fps)] if fps else []) + \
                    ['--disable-vsync', '--quit-after', '60000', '--scene', 'res://tests/%s.tscn' % scene, '--', part]
                running.append((part, log, time.time(), subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **quiet)))
            for r in list(running):
                part, log, since, p = r
                late = time.time() - since > 240
                if p.poll() is None and not late:
                    continue
                if late:
                    p.kill()
                p.wait()
                log.seek(0)
                text = log.read()
                log.close()
                running.remove(r)
                with open(os.path.join(out, 'log-%s.txt' % part), 'w', encoding='utf-8') as f:
                    f.write(text)
                fails = re.findall(r'^FAIL\s+(.*)', text, re.M) + ['script error: ' + x for x in re.findall(r'^SCRIPT ERROR:?\s*(.*)', text, re.M)[:3]]
                if late:
                    fails.append('it did not finish in 240 s')
                elif p.returncode and not fails:
                    fails.append('Godot closed by itself, code %s' % p.returncode)
                results[part] = dict(passed=len(re.findall(r'^ok ', text, re.M)), failed=fails)
                room += [float(x) for x in re.findall(r'^\w+\s+Room between the lower legs(?!.*fast).*?: (-?[\d.]+)', text, re.M)]
                said.append('%-6s %-12s %3d checks pass' % ('FAIL' if fails else 'ok', part, results[part]['passed']) + ''.join('\n       ' + x for x in fails))
                if fails:
                    print('FAIL   %s, %d of %d checks' % (part, len(fails), len(fails) + results[part]['passed']) + ''.join('\n       ' + x for x in fails[:8]) + ('\n       and %d more in log-%s.txt' % (len(fails) - 8, part) if fails[8:] else ''), flush=True)
            time.sleep(0.05)
    finally:
        for part, log, since, p in running:
            p.kill()
            p.wait()
    for name in ('route', 'film'):
        frames = os.path.join(out, 'frames-' + name)
        if os.path.isdir(frames) and os.listdir(frames):
            if not ffmpeg:
                print('no ffmpeg: the frames stay in ' + frames)
                continue
            film = os.path.join(out, name + '.mp4')
            if not subprocess.run([ffmpeg, '-v', 'error', '-y', '-framerate', '30', '-i', os.path.join(frames, '%05d.jpg'), '-c:v', 'libx264', '-crf', '21', '-pix_fmt', 'yuv420p', film], **quiet).returncode:
                shutil.rmtree(frames)
                print('VIDEO ' + film)
    if ffmpeg and not args.only:
        look(out, ffmpeg, quiet)
    with open(os.path.join(out, 'summary.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(said) + '\n')
    if room:
        print('ROOM between the lower legs in turns, not fast: %.2f m at the least' % min(room))
    bad = sum(len(r['failed']) for r in results.values())
    rep = folder.report()
    rep['godot'] = dict(glb=sha(os.path.join(project, 'machine', folder.name + '.glb')), draft=args.draft, complete=not args.only, passed=sum(r['passed'] for r in results.values()), failures={k: r['failed'] for k, r in results.items() if r['failed']})
    folder.save(rep)
    print('%s in Godot: %d checks pass, %d fail. Pictures, logs and summary.txt: %s' % ('FAILED' if bad else 'PASS', rep['godot']['passed'], bad, out))
    return bad
