"""Small pieces of long files: `forge.py ref` (the library) and `forge.py shape` (one machine). Only reads; needs no Blender.

Everything comes from the files themselves at the moment of asking, so there is no second description that could grow old."""
import ast
import builtins
import difflib
import fnmatch
import math
import os
import re


class Unknown(Exception):
    """What was asked for does not exist; the message says what does."""


def source(path):
    with open(path, encoding='utf-8-sig') as f:
        text = f.read()
    try:
        return text.splitlines(), ast.parse(text)
    except SyntaxError as e:
        raise Unknown('%s, line %s: %s\n  %s' % (path, e.lineno, e.msg, (e.text or '').strip()))


def near(name, names):
    low = {n.lower(): n for n in names}
    found = [low[n] for n in difflib.get_close_matches(name.lower(), low, 5, 0.6)]
    return found + [n for n in names if name.lower() in n.lower() and n not in found][:8 - len(found)]


def span(node):
    return min([node.lineno] + [d.lineno for d in getattr(node, 'decorator_list', [])]), node.end_lineno


def bound(node):
    """Names that a statement of the top level gives a value to; what happens inside a function or a comprehension stays there."""
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        return set()
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {(a.asname or a.name).split('.')[0] for a in node.names} - {'*'}
    out = {node.id} if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) else set()
    for c in ast.iter_child_nodes(node):
        out |= bound(c)
    return out


def free(node, inside=frozenset()):
    """(name, line) of what a piece of code reads and does not make itself: arguments and comprehension variables do not count."""
    if isinstance(node, ast.Name):
        return {(node.id, node.lineno)} if isinstance(node.ctx, ast.Load) and node.id not in inside else set()
    out = set()
    if isinstance(node, (ast.FunctionDef, ast.Lambda)):
        a = node.args
        for d in a.defaults + [d for d in a.kw_defaults if d] + getattr(node, 'decorator_list', []):
            out |= free(d, inside)
        own = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [y for y in (a.vararg, a.kwarg) if y]}
        body = node.body if isinstance(node.body, list) else [node.body]
        for s in body:
            own |= bound(s)
        for s in body:
            out |= free(s, inside | own)
        return out
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        for g in node.generators:
            inside = inside | bound(g.target)
    if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id not in inside:
        out.add((node.target.id, node.lineno))
    for c in ast.iter_child_nodes(node):
        out |= free(c, inside)
    return out


# ---- the library ----

class Library:
    def __init__(self, root):
        self.root, self.lib = root, os.path.join(root, 'lib', 'mechaforge')
        with open(os.path.join(root, 'lib', 'README.md'), encoding='utf-8') as f:
            self.readme = f.read().splitlines()
        self.names, self.files = {}, {}                                              # name -> (module, statement); module -> lines
        self.collect('kit')
        self.rows = {}
        for line in self.section('shape.py'):
            if line.startswith('|') and line.count('|') >= 3:
                cell = line.split('|')[1]
                for n in re.findall(r'(\w+)\(', cell) + [n for q in re.findall(r'`([\w ]+)`', cell) for n in q.split()]:
                    if n in self.names:
                        self.rows.setdefault(n, line)

    def collect(self, module, only=None):
        """Follows the imports of kit.py, so a new function of the library shows up by itself."""
        path = os.path.join(self.lib, module + '.py')
        if module not in self.files:
            self.files[module] = source(path)
        for s in self.files[module][1].body:
            if isinstance(s, ast.ImportFrom) and s.level and s.module:
                star = any(a.name == '*' for a in s.names)
                names = None if star else {a.name for a in s.names}
                if only is None or star or names & only:
                    self.collect(s.module, only if star else names if only is None else names & only)
            elif not isinstance(s, (ast.Import, ast.ImportFrom)):
                for n in bound(s):
                    if not n.startswith('_') and (only is None or n in only):
                        self.names.setdefault(n, (module, s))

    def heads(self):
        """(line, depth, title) of every heading outside the code blocks."""
        out, code = [], False
        for i, line in enumerate(self.readme):
            code ^= line.startswith('```')
            m = None if code else re.match(r'(#{2,}) (.*)', line)
            if m:
                out.append((i, len(m[1]), m[2]))
        return out

    def section(self, title):
        plain = [(i, d, t, t.replace('`', '').lower()) for i, d, t in self.heads()]
        ask = title.replace('`', '').strip('# ').lower()
        hits = [h for h in plain if h[3] == ask] or [h for h in plain if h[3].startswith(ask)]
        if len(hits) != 1:
            return []
        i, depth = hits[0][:2]
        end = next((j for j, d, _, _ in plain if j > i and d <= depth), len(self.readme))
        return self.readme[i:end]

    def index(self):
        out = ['Sections of lib/README.md:  forge.py ref "Clip contract"']
        out += ['  %s%s' % ('  ' * (d - 2), t.replace('`', '')) for _, d, t in self.heads()]
        out += ['', 'Names that shape.py can use:  forge.py ref form panel']
        groups = {}
        for n, line in self.rows.items():
            groups.setdefault(line, []).append(n)
        out += ['  %-48s %s' % (' '.join(ns), line.split('|')[2].strip()[:110]) for line, ns in groups.items()]
        rest = {}
        for n, (m, s) in self.names.items():
            if n not in self.rows:
                rest.setdefault(m, []).append(n)
        out += ['', 'Also there, by file:'] + ['  %-10s %s' % (m, ' '.join(sorted(ns))) for m, ns in rest.items()]
        return out

    def example(self, name):
        """The shortest statement of the template, or of the guides, that calls it."""
        lines, tree = source(os.path.join(self.root, 'templates', 'machine', 'shape.py'))
        best = None
        for s in ast.walk(tree):
            if isinstance(s, (ast.Expr, ast.Assign)) and any(isinstance(c, ast.Call) and getattr(c.func, 'id', None) == name for c in ast.walk(s)):
                text = [x.strip() for x in lines[s.lineno - 1:s.end_lineno]]
                if best is None or len(' '.join(text)) < len(' '.join(best)):
                    best = text
        if best:
            return best
        guides = os.path.join(self.root, 'skills', 'model-mecha', 'references')
        for f in sorted(os.listdir(guides)):
            with open(os.path.join(guides, f), encoding='utf-8') as h:
                for block in re.findall(r'```python\n(.*?)```', h.read(), re.S):
                    for line in block.splitlines():
                        if re.search(r'(?<!def )\b%s\(' % re.escape(name), line):
                            return [line.strip()]
        return []

    @staticmethod
    def arguments(f):
        return ast.unparse(f.args).partition(', ')[2]                                # without self

    def about(self, name):
        module, s = self.names[name]
        lines, _ = self.files[module]
        a, b = span(s)
        doc = ast.get_docstring(s) if isinstance(s, (ast.FunctionDef, ast.ClassDef)) else None
        if isinstance(s, ast.FunctionDef):
            head = '%s(%s)' % (name, ast.unparse(s.args))
        elif isinstance(s, ast.ClassDef):
            init = next((f for f in s.body if isinstance(f, ast.FunctionDef) and f.name == '__init__'), None)
            head = 'class %s(%s)' % (name, self.arguments(init) if init else '')
        else:
            head = name
        out = ['%s    [lib/mechaforge/%s.py:%d-%d]' % (head, module, a, b)]
        if doc:
            out += ['  ' + x for x in doc.splitlines()]
        if isinstance(s, ast.ClassDef):
            for f in s.body:
                if isinstance(f, ast.FunctionDef) and not f.name.startswith('__'):
                    out.append('  .%s(%s)  %s' % (f.name, self.arguments(f), ' '.join((ast.get_docstring(f) or '').split())))
        if name in self.rows:
            out.append('  README: ' + ' | '.join(x.strip() for x in self.rows[name].strip('| ').split(' | ')))
        if not doc:                                                                  # no words for it: then the code is the shortest description
            out += ['  ' + x for x in lines[a - 1:b][:24]] + (['  ... %d lines more' % (b - a - 23)] if b - a >= 24 else [])
        use = self.example(name)
        if use:
            out += ['  example: ' + use[0]] + ['           ' + x for x in use[1:4]] + (['           ...'] if use[4:] else [])
        return out


def ref(root, asked):
    lib = Library(root)
    if not asked:
        return lib.index()
    out, wrong = [], []
    for a in asked:
        got = lib.about(a) if a in lib.names else lib.section(a)
        if got:
            out += got + ['']
        else:
            titles = [t.replace('`', '') for _, _, t in lib.heads()]
            wrong.append('%s: no such name or section.%s' % (a, ' Near: ' + ', '.join(near(a, list(lib.names) + titles)) if near(a, list(lib.names) + titles) else ' `ref` alone lists all.'))
    if wrong:
        if out:
            print('\n'.join(out))
        raise Unknown('\n'.join(wrong))
    return out[:-1]


# ---- one machine ----

def calls(node, name):
    return [c for c in ast.walk(node) if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == name]


def words(node, known=()):
    """The text of an argument; what is only known while it runs becomes `*`."""
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return words(node.left, known) + words(node.right, known)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return re.sub(r'%[-+ 0-9.]*[a-zA-Z]', '*', words(node.left, known))
    if isinstance(node, ast.JoinedStr):
        return ''.join(words(v, known) if isinstance(v, ast.Constant) else '*' for v in node.values)
    return '*'


class Shape:
    """shape.py cut into blocks: a block goes from the `Pal()` of a part to the statement that makes it; everything else stays between them."""

    def __init__(self, path):
        self.lines, self.tree = source(path)
        self.top = self.tree.body
        self.makers = {}                                                             # own functions that call part(): name -> [(name argument, bone argument)]
        for _ in range(3):                                                           # also functions that call such a function
            for s in self.top:
                if isinstance(s, ast.FunctionDef):
                    got = self.parts(s)
                    if got:
                        args = [a.arg for a in s.args.args]
                        self.makers[s.name] = [tuple(args.index(e.id) if isinstance(e, ast.Name) and e.id in args else e for e in (n, b)) for n, b, _ in got]
        self.blocks, last = [], 0                                                    # (first line, last line, statements, [(part, bone)])
        start = None
        for i, s in enumerate(self.top):
            got = [] if isinstance(s, (ast.FunctionDef, ast.ClassDef)) else self.parts(s)
            if got:
                first = start if start is not None else i
                self.blocks.append((max(span(self.top[first])[0], last + 1), s.end_lineno, self.top[first:i + 1], [(words(n), b if isinstance(b, str) else words(b).replace('**', '*')) for n, b, _ in got]))
                start, last = None, s.end_lineno
            elif start is None and isinstance(s, ast.Assign) and calls(s, 'Pal'):
                start = i

    def parts(self, node):
        """(name, bone, call) of every part that this statement makes, as pieces of code."""
        out = []
        for c in calls(node, 'part'):
            kw = {k.arg: k.value for k in c.keywords}
            pos = c.args + [None, None]
            out.append((pos[0] or kw.get('name'), pos[1] or kw.get('bone'), c))
        for c in calls(node, 'telescope'):
            n = c.args[0] if c.args else next(k.value for k in c.keywords if k.arg == 'name')
            t = words(n)
            base, end = (t[:-2], '_*') if t.endswith('_*') else (t, '')
            out.append((n, '%s_sleeve%s + %s_rod%s' % (base, end, base, end), c))
        for m, made in self.makers.items():
            for c in calls(node, m):
                for n, b in made:
                    n, b = (c.args[x] if isinstance(x, int) and x < len(c.args) else None if isinstance(x, int) else x for x in (n, b))
                    out.append((n, b, c))
        return sorted(out, key=lambda t: (t[2].lineno, t[2].col_offset))

    def between(self):
        """The lines that belong to no part, as (first, last)."""
        out, at = [], 1
        for a, b, _, _ in self.blocks:
            if a > at:
                out.append((at, a - 1))
            at = b + 1
        if at <= len(self.lines):
            out.append((at, len(self.lines)))
        return out

    def index(self):
        out, rows = ['%d lines, %d characters' % (len(self.lines), sum(len(x) + 1 for x in self.lines)), '', '%-34s %-26s %-11s %s' % ('PART', 'BONE', 'LINES', 'CHARACTERS')], []
        for a, b, _, made in self.blocks:
            size = sum(len(x) + 1 for x in self.lines[a - 1:b])
            for i, (n, bone) in enumerate(dict.fromkeys(made)):
                rows.append('%-34s %-26s %-11s %s' % (n, bone, '%d-%d' % (a, b), size if not i else 'same block'))
        out += rows + ['', 'OUTSIDE THE PARTS']
        inside = {id(s) for _, _, ss, _ in self.blocks for s in ss}
        joints = []
        for s in self.top:
            if id(s) in inside or isinstance(s, (ast.Import, ast.ImportFrom)) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
                continue
            a, b = span(s)
            if calls(s, 'joint') and not isinstance(s, ast.FunctionDef):
                joints.append('%d' % a if a == b else '%d-%d' % (a, b))
                continue
            text = 'def %s(%s)' % (s.name, ast.unparse(s.args)) if isinstance(s, ast.FunctionDef) else ' '.join(sorted(bound(s))) or self.lines[a - 1].strip()
            out.append('  %-9s %s' % ('%d' % a if a == b else '%d-%d' % (a, b), text[:110]))
        if joints:
            out.append('  joints:   ' + ', '.join(joints))
        return out

    def find(self, ask):
        """Exact names first, then names that are only known while it runs, such as Shoulder_* for Shoulder_L, then beginnings."""
        low = ask.lower()
        every = [(i, n.lower()) for i, b in enumerate(self.blocks) for n, _ in b[3]]
        for same in (lambda n: n == low or n.replace('_*', '') == low,
                     lambda n: re.sub(r'[*_]', '', n) and fnmatch.fnmatch(low, n), lambda n: fnmatch.fnmatch(n, low + '*'), lambda n: not re.sub(r'[*_]', '', n) and fnmatch.fnmatch(low, n)):
            hits = sorted({i for i, n in every if same(n)})
            if hits:
                return hits
        names = list(dict.fromkeys(n for b in self.blocks for n, _ in b[3]))
        raise Unknown('%s: no such part. %s: %s' % (ask, 'Near' if near(ask, names) else 'Parts', ', '.join(near(ask, names) or names)))

    def needs(self, statements):
        """Where the names that the block takes from the rest of the file get their value, and what those need in turn; and the names of the library."""
        first, last = span(statements[0])[0], statements[-1].end_lineno
        reads, made = set(), {}
        for s in statements:
            for n in bound(s):
                made.setdefault(n, s.lineno)
            reads |= {(n, line) for n, line in free(s)}
        todo = [n for n, line in sorted(reads, key=lambda x: x[1]) if n not in made or line < made[n]]
        seen, here, library = set(), [], []
        brought = {n for s in self.top if isinstance(s, (ast.Import, ast.ImportFrom)) for n in bound(s)}
        while todo:
            n = todo.pop(0)
            if n in seen:
                continue
            seen.add(n)
            where = [s for s in self.top if n in bound(s) and not isinstance(s, (ast.Import, ast.ImportFrom)) and not (first <= s.lineno <= last)]
            before = [s for s in where if s.lineno < first]
            use = [s for s in where if isinstance(s, (ast.FunctionDef, ast.ClassDef))][-1:] or before[-1:] or where[:1]
            if use:
                a, b = span(use[0])
                here.append((n, a, b))
                todo += [m for m, _ in sorted(free(use[0]), key=lambda x: x[1])]
            elif n not in made and n not in brought and not hasattr(builtins, n):
                library.append(n)
        return here, library

    def show(self, i):
        a, b, statements, made = self.blocks[i]
        bones = {w for _, bone in made for w in bone.split(' + ')}
        out = ['%s  (lines %d-%d)' % (', '.join('%s on %s' % m for m in dict.fromkeys(made)), a, b)]
        out += ['%5d  %s' % (n, self.lines[n - 1]) for n in range(a, b + 1)]
        here, library = self.needs(statements)
        if here:
            out.append('From the rest of the file:')
            for n, x, y in here:
                line = self.lines[x - 1].strip()
                out.append('  %-14s %-9s %s' % (n, '%d' % x if x == y else '%d-%d' % (x, y), line[:150]))
        for c in calls(self.tree, 'joint'):
            if any(self.same(words(e), w) for e in c.args[1:3] for w in bones):
                out.append('  %-14s %-9d %s' % ('joint', c.lineno, ast.unparse(c)[:150]))
        library = [n for n in library if n not in ('Matrix', 'Vector', 'bmesh') and not hasattr(math, n)]
        if library:
            out.append('From the library (forge.py ref NAME): ' + ' '.join(sorted(library)))
        return out

    @staticmethod
    def same(a, b):
        return min(len(re.sub(r'[*_]', '', x)) for x in (a, b)) > 2 and (fnmatch.fnmatch(a, b) or fnmatch.fnmatch(b, a))


def shape(folder, asked):
    s = Shape(os.path.join(folder, 'shape.py'))
    if not asked:
        return s.index() + ['', 'One part with everything it uses: forge.py shape FOLDER PART']
    out = []
    for i in dict.fromkeys(i for a in asked for i in s.find(a)):
        out += s.show(i) + ['']
    return out[:-1]
