"""Parser/serializador mínimo de S-expressions (formato KiCad)."""
import re
TOK = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)', re.S)

class Sym(str):
    """Átomo não-aspado."""

def parse(text):
    stack, cur = [], []
    for m in TOK.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append(cur); cur = []
        elif t == ')':
            done = cur; cur = stack.pop(); cur.append(done)
        elif t.startswith('"'):
            cur.append(t[1:-1].replace('\\"', '"').replace('\\\\', '\\'))
        else:
            cur.append(Sym(t))
    return cur[0]

def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'

def dump(e, ind=0):
    if isinstance(e, list):
        simple = all(not isinstance(x, list) for x in e)
        if simple:
            return '(' + ' '.join(dump(x) for x in e) + ')'
        parts = []
        head = []
        for x in e:
            if isinstance(x, list): break
            head.append(dump(x))
        rest = e[len(head):]
        s = '(' + ' '.join(head)
        for x in rest:
            s += '\n' + '  ' * (ind + 1) + dump(x, ind + 1)
        return s + ')'
    if isinstance(e, Sym):
        return str(e)
    if isinstance(e, str):
        return q(e)
    if isinstance(e, float):
        return ('%.4f' % e).rstrip('0').rstrip('.') if e != int(e) else str(int(e))
    return str(e)

def find(e, key):
    return [x for x in e if isinstance(x, list) and x and x[0] == key]

def find1(e, key):
    r = find(e, key)
    return r[0] if r else None
