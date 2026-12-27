"""What is known about a machine folder: hashes, report.json and whether its result is approved. Plain Python."""
import hashlib
import json
import os

LIB = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(LIB, 'VERSION'), encoding='utf-8') as _f:
    VERSION = _f.read().strip()


ONLY_SHOW = 'film.py', 'compare.py', 'godot.py', 'glb.py'


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


class Folder:
    def __init__(self, path):
        self.dir = os.path.abspath(path)
        self.data = json.load(open(self.path('mecha.json'), encoding='utf-8'))
        self.name = self.data['name']
        self.blend, self.glb = self.path(self.name + '.blend'), self.path(self.name + '.glb')
        self.draft = self.path(self.name + '.draft.glb')

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def report(self):
        try:
            with open(self.path('report.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save(self, report):
        with open(self.path('report.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(report, f, indent=1)

    def sources(self):
        """One hash of everything that decides the result: mecha.json, shape.py and this library, without the files that only make pictures or copies."""
        h = hashlib.sha256()
        for p in [self.path('mecha.json'), self.path('shape.py')] + sorted(os.path.join(LIB, n) for n in os.listdir(LIB) if n.endswith('.py') and n not in ONLY_SHOW):
            with open(p, 'rb') as f:
                h.update(os.path.basename(p).encode() + b'\0' + f.read().replace(b'\r\n', b'\n') + b'\0')
        return h.hexdigest()

    def edited_by_hand(self):
        """The .blend is not the one that `build` wrote, or came from a hand edit before."""
        if not os.path.exists(self.blend):
            return False
        b = self.report().get('build', {})
        return b.get('from_blend', False) or b.get('blend') != sha(self.blend)

    def doubts(self):
        """Why the current files cannot be called finished; empty when every check passed for exactly these files."""
        r = self.report()
        b, c = r.get('build'), r.get('check')
        if not b or not os.path.exists(self.blend) or not os.path.exists(self.draft):
            return ['nothing is built: run build']
        out = []
        if b['sources'] != self.sources():
            out.append('mecha.json, shape.py or the library changed after the last build: run build and check')
        if b['blend'] != sha(self.blend):
            out.append('the .blend was changed after the last build: run build --from-blend and check')
        if b['draft'] != sha(self.draft):
            out.append('the draft .glb is not the one that was built: run build and check')
        if out:
            return out
        if not c or any(c.get(k) != b[k] for k in ('sources', 'blend', 'draft')):
            return ['the last build was not checked: run check']
        if not c['complete']:
            return ['only a part of the checks was run: run check without --only']
        return ['%d checks fail:' % len(c['failures'])] + c['failures'] if c['failures'] else []
