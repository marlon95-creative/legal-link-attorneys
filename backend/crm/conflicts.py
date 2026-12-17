"""Conflict-of-interest search. Checks ALL clients, client contacts and matter parties, regardless of who may see them."""
import re

ADVERSE = re.compile(r'opposing|defendant|respondent|related|guarantor|lender', re.I)


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', str(s or '').lower()).strip()


def name_score(a, b):
    x, y = norm(a), norm(b)
    if not x or not y:
        return 0
    if x == y:
        return 1
    tx, ty = set(x.split()), set(y.split())
    common = len([t for t in tx if t in ty and len(t) > 2])
    if not common:
        return 0
    return 0.75 if common / min(len(tx), len(ty)) >= 0.67 and common >= min(2, len(tx), len(ty)) else 0


def run_conflict_check(names, client_id=None, exclude_matter_id=None):
    from .models import Client
    from matters.models import Matter
    clients = list(Client.objects.all())
    own = next((c.name for c in clients if client_id and str(c.id) == str(client_id)), None)
    matters = list(Matter.objects.all())
    hits, seen = [], set()

    def add(h):
        k = (h['name'], h['with'], h['role'])
        if k not in seen:
            seen.add(k)
            hits.append(h)

    for n in [str(x).strip() for x in names if str(x).strip()]:
        is_own = bool(own) and name_score(n, own) == 1
        if not is_own:
            for c in clients:
                s = name_score(n, c.name)
                if s:
                    add({'name': n, 'with': c.name, 'role': 'Existing or former client', 'level': 'Exact' if s == 1 else 'Similar'})
                for p in c.contacts or []:
                    s2 = name_score(n, p.get('name'))
                    if s2:
                        add({'name': n, 'with': p.get('name'), 'role': f"{p.get('role', 'Contact')} of {c.name}", 'level': 'Exact' if s2 == 1 else 'Similar'})
        for m in matters:
            if exclude_matter_id and str(m.id) == str(exclude_matter_id):
                continue
            for p in m.parties or []:
                s = name_score(n, p.get('name'))
                if not s or (is_own and not ADVERSE.search(p.get('role', ''))):
                    continue
                add({'name': n, 'with': p.get('name'), 'role': f"{p.get('role', 'Party')} in {m.ref or 'pending matter'}", 'level': 'Exact' if s == 1 else 'Similar'})
    return hits
