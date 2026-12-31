"""Overall grades, in one place for both sites and the scanner.

Moved from https://github.com/CivicWorks/alonovo-shop design/build.py, rules in that repo's README:
findings average into their group (Value.display_group), groups into their area (Value.area), areas into the
overall grade, each counting equally; at least 2 issues checked (findings, whatever their groups), running detention or deportation for ICE
is an F overall (an F on a value marked is_disqualifying: ICE detention and deportation), then a curve inside the
company's own category (Company.category) where the best gets an A.
Tobacco and private prisons run from D to F, with no curve. Every company gets both grades: on the curve
(the default) and plain. A company without enough findings of its own (a brand) shows its owner's grades
(Company.parent), marked with 'owner'.
"""
import collections
import hashlib

from django.core.cache import cache
from django.db.models import Count, Max

from .models import Claim, Company, CompanyValueSnapshot, Value

D_TO_F = {'Tobacco', 'Private prisons'}       # never better than D+, and no curve, so better and worse still differ
ISSUES = 2                                    # issues checked (values with a finding) before a company gets an overall grade;
                                              # groups only decide how findings are averaged, not how many count


def letter(score):
    e = score + 1e-9
    for low, step, name in ((.8, 2/30, 'A'), (.3, 1/6, 'B'), (-.1, 2/15, 'C'), (-.5, 2/15, 'D')):
        if e >= low:
            return name + ('+' if e >= low + 2*step else '' if e >= low + step else '-')
    return 'F'


def groups(snapshots, values):
    """Issue groups of one company: each group's average score and letter, and the findings in it.
    A group with an F on a disqualifying value is an F, and makes the company an F overall."""
    found = collections.OrderedDict()
    for s in snapshots:
        v = values.get(s.value_id)
        if v:
            found.setdefault(v.display_group or v.name, []).append(s)
    out = []
    for name, snaps in found.items():
        fail = any(values[s.value_id].is_disqualifying and s.grade.startswith('F') for s in snaps)
        score = -1 if fail else sum(s.score for s in snaps) / len(snaps)
        area = next((values[s.value_id].area for s in snaps if values[s.value_id].area), '') or name
        out.append({'n': name, 'a': area, 's': round(score, 3), 'g': 'F' if fail else letter(score), 'x': fail,
                    'i': [{'n': values[s.value_id].name, 'g': s.grade, 't': s.display_text, 'u': s.claim_uris} for s in snaps]})
    return out


def raw(gs):
    if any(g['x'] for g in gs):
        return 'F'
    if sum(len(g['i']) for g in gs) < ISSUES:
        return None
    areas = collections.defaultdict(list)
    for g in gs:
        areas[g['a']].append(g['s'])
    return sum(sum(s) / len(s) for s in areas.values()) / len(areas)


GRADE_ORDER = [f'{x}{s}' for x in 'ABCD' for s in ('+', '', '-')] + ['F']


def grade_rank(grade):
    """0 for A+, up to 12 for F; None for no overall grade. Lower is better."""
    return GRADE_ORDER.index(grade) if grade in GRADE_ORDER else None


def curve(score, ranked):
    if score is None or score == 'F':
        return score
    below = sum(1 for n in ranked if n < score - 1e-9)
    same = sum(1 for n in ranked if abs(n - score) <= 1e-9)
    place, start = 1 - (below + same/2) / len(ranked), 0
    for name, share in (('A', .1), ('B', .25), ('C', .35), ('D', .2)):
        if place < start + share:
            part = (place - start) / share
            return name + ('+' if part < 1/3 else '' if part < 2/3 else '-')
        start += share
    return 'F'


def compute(exclude=()):
    """Grades of every company. exclude: value slugs left out (the shop leaves out sources it may not copy).
    Returns company id -> {grade (on the curve), plain (no curve), category, peers (graded in its category), groups}."""
    values = {v.slug: v for v in Value.objects.all() if v.slug not in exclude}
    companies = list(Company.objects.prefetch_related('value_snapshots'))
    gs = {c.id: groups(c.value_snapshots.all(), values) for c in companies}
    where = {c.id: c.category for c in companies}
    peers = collections.defaultdict(list)
    for i, g in gs.items():
        if raw(g) is not None:
            peers[where[i]].append(raw(g))
    out = {}
    for c in companies:
        i, g = c.id, gs[c.id]
        score, ranked = raw(g), sorted(s for s in peers[where[i]] if s != 'F')
        if where[i] in D_TO_F and isinstance(score, float):
            grade = plain = letter(min(score, -.2))
        elif where[i] is None:                                   # not in a category yet: nothing to curve against
            grade = plain = letter(score) if isinstance(score, float) else score
        else:
            grade = curve(score, ranked)
            if isinstance(score, float) and score == ranked[-1] and grade[0] != 'A':
                grade = 'A-'                                     # someone in every category has an A
            plain = letter(score) if isinstance(score, float) else score
        out[i] = {'grade': grade, 'plain': plain, 'category': where[i], 'peers': len(peers[where[i]]), 'groups': g, 'owner': None}
    parents = {c.id: c.parent_id for c in companies}
    for i, x in out.items():
        if x['grade'] is None:
            owner, seen = parents.get(i), {i}
            while owner and owner not in seen and out[owner]['grade'] is None:   # nearest owner with a grade
                seen.add(owner)
                owner = parents.get(owner)
            if owner and owner not in seen:
                x.update(grade=out[owner]['grade'], plain=out[owner]['plain'], owner=owner)
    return out


CACHE_SECONDS = 60   # import commands rewrite snapshots in place, which data_version() cannot see


def data_version():
    """Changes when snapshots, claims, companies or values are added or edited."""
    s = CompanyValueSnapshot.objects.aggregate(n=Count('id'), m=Max('id'))
    return (s['n'], s['m'], Claim.objects.aggregate(m=Max('id'))['m'], Company.objects.aggregate(m=Max('updated_at'))['m'],
            Value.objects.aggregate(m=Max('updated_at'))['m'])


def all_grades(exclude=()):
    """compute(), cached while the data stays the same, for up to CACHE_SECONDS."""
    exclude = tuple(sorted(exclude))
    key = 'grades:' + hashlib.sha256(repr((data_version(), exclude)).encode()).hexdigest()
    return cache.get_or_set(key, lambda: compute(exclude), CACHE_SECONDS)


def company_grade(company, curved=True):
    g = all_grades().get(company.id)
    return g and g['grade' if curved else 'plain']
