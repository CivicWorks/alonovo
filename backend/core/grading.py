"""Overall grades, in one place for both sites and the scanner.

Moved from https://github.com/CivicWorks/alonovo-shop design/build.py, rules in that repo's README:
average inside a group, average the groups, at least 2 groups, running detention or deportation for ICE
is an F overall, then a curve inside the company's own category where the best gets an A.
Tobacco and private prisons run from D to F, with no curve. Every company gets both grades: on the curve
(the default) and plain.
"""
import collections
import threading
import time

from django.db.models import Count, Max

from .models import Claim, Company, CompanyValueSnapshot, Value

D_TO_F = {'Tobacco', 'Private prisons'}       # never better than D+, and no curve, so better and worse still differ
ISSUES = 2                                    # issues checked before a company gets an overall grade
ICE_GROUP = 'ICE Collaboration'

# Draft categories, by name first, then by Alonovo's own sector label. set_categories writes them to Company.category.
CATEGORY = {
    'Big stores and groceries': ['Costco', 'Walmart', 'Target', 'Kroger', 'Amazon', 'Dollar General', 'Dollar Tree',
        'Walgreens Boots Alliance', 'Tesco', "Casey's"],
    'Specialty stores': ['Home Depot', "Lowe's Cos.", 'Best Buy Co. Inc.', 'AutoZone Inc', "O'Reilly Automotive", 'Genuine Parts',
        'Tractor Supply Company', 'Ulta Beauty', 'Williams-Sonoma, Inc.', "Dick's Sporting Goods", 'REI Co-op', 'Advance Auto Parts'],
    'Clothes and shoes': ['Nike, Inc.', 'Gap Inc.', 'Ross Stores', 'TJX Companies Inc.', 'Deckers Brands', 'PVH Corp.',
        'Ralph Lauren Corporation', 'Lululemon Athletica', 'Tapestry, Inc.', 'VF Corporation', 'L Brands Inc.'],
    'Food and drink': ['General Mills', 'McCormick & Company', 'Mondelez International', 'Sysco Corp.', 'Archer-Daniels-Midland Co',
        'Cabot Creamery', 'Campbell Soup', 'Conagra Brands', 'Constellation Brands', 'Monster Beverage'],
    'Household and beauty': ['Church & Dwight', 'Estée Lauder', 'Procter & Gamble', 'Unilever', 'Bath & Body Works', 'Clorox',
        'Colgate-Palmolive', "L'Oréal", 'Seventh Generation', "Tom's of Maine", 'Newell Brands', 'Whirlpool Corp.', 'Mohawk Industries'],
    'Restaurants': ['Yum! Brands', 'Darden Restaurants'],
    'Travel': ['Hilton Worldwide Holdings Inc', 'Royal Caribbean Group', 'Carnival Corporation', 'Las Vegas Sands', 'MGM Resorts',
        'Norwegian Cruise Line Holdings', 'Wynn Resorts', 'Expedia', 'American Airlines Group'],
    'Cars': ['Ford Motor Company', 'Aptiv PLC', 'Carmax Inc', 'Carvana'],
    'Technology': ['Garmin Ltd.', 'DoorDash', 'EPAM Systems'],
    'Toys and games': ['Hasbro Inc.'],
    'Tobacco': ['Altria Group Inc', 'Philip Morris International'],
}
SECTOR = {'Apparel': 'Clothes and shoes', 'Food Manufacturing': 'Food and drink', 'Beverages': 'Food and drink', 'Restaurants': 'Restaurants',
          'Technology': 'Technology', 'Information Technology': 'Technology', 'Banking': 'Banks and finance', 'Financials': 'Banks and finance',
          'Conglomerate': 'Banks and finance', 'Automotive': 'Cars', 'Airlines': 'Travel', 'Hospitality': 'Travel',
          'Telecommunications': 'Phone, TV and media', 'Telecommunications/Media': 'Phone, TV and media',
          'Communication Services': 'Phone, TV and media', 'Entertainment': 'Phone, TV and media', 'Logistics': 'Industrials',
          'Manufacturing': 'Industrials', 'Industrials': 'Industrials', 'Services': 'Industrials', 'Defense': 'Industrials', 'Chemicals': 'Materials', 'Materials': 'Materials',
          'Energy': 'Oil and gas', 'Oil & Gas': 'Oil and gas', 'Utilities': 'Utilities', 'Health Care': 'Health care', 'Real Estate': 'Real estate',
          'Private Prisons': 'Private prisons'}


def category_for(name, sector):
    return next((k for k, names in CATEGORY.items() if name in names), None) or SECTOR.get(sector)


def letter(score):
    e = score + 1e-9
    for low, step, name in ((.8, 2/30, 'A'), (.3, 1/6, 'B'), (-.1, 2/15, 'C'), (-.5, 2/15, 'D')):
        if e >= low:
            return name + ('+' if e >= low + 2*step else '' if e >= low + step else '-')
    return 'F'


def groups(snapshots, values, direct):
    """Issue groups of one company: each group's average score and letter, and the findings in it.
    direct: the company runs detention or deportation for ICE, so its ICE group is an F."""
    found = collections.OrderedDict()
    for s in snapshots:
        v = values.get(s.value_id)
        if v:
            found.setdefault(v.display_group or v.name, []).append(s)
    out = []
    for name, snaps in found.items():
        fail = name == ICE_GROUP and direct
        score = -1 if fail else sum(s.score for s in snaps) / len(snaps)
        out.append({'n': name, 's': round(score, 3), 'g': 'F' if fail else letter(score), 'x': fail,
                    'i': [{'n': values[s.value_id].name, 'g': s.grade, 't': s.display_text, 'u': s.claim_uris} for s in snaps]})
    return out


def raw(gs):
    if any(g['x'] for g in gs):
        return 'F'
    return sum(g['s'] for g in gs) / len(gs) if len(gs) >= ISSUES else None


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


def ice_roles():
    """Company URI -> its latest ICE_ROLE claim (kind in label: direct, indirect, stores)."""
    roles = {}
    for c in Claim.objects.filter(claim_type='ICE_ROLE').order_by('effective_date', 'created_at'):
        roles[c.subject] = c
    return roles


def compute(exclude=()):
    """Grades of every company. exclude: value slugs left out (the shop leaves out sources it may not copy).
    Returns company id -> {grade (on the curve), plain (no curve), category, peers (graded in its category), groups}."""
    values = {v.slug: v for v in Value.objects.all() if v.slug not in exclude}
    direct = {u for u, c in ice_roles().items() if c.label == 'direct'}
    companies = list(Company.objects.prefetch_related('value_snapshots'))
    gs = {c.id: groups(c.value_snapshots.all(), values, c.uri in direct) for c in companies}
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
        out[i] = {'grade': grade, 'plain': plain, 'category': where[i], 'peers': len(peers[where[i]]), 'groups': g}
    return out


_lock = threading.Lock()
_memo = {}
TTL = 60   # seconds; snapshots are rewritten in place by import commands, so the key alone can miss a change


def _key():
    s = CompanyValueSnapshot.objects.aggregate(n=Count('id'), m=Max('id'))
    return (s['n'], s['m'], Claim.objects.aggregate(m=Max('id'))['m'], Company.objects.aggregate(m=Max('updated_at'))['m'],
            Value.objects.aggregate(m=Max('updated_at'))['m'])


def all_grades(exclude=()):
    """compute(), remembered for up to TTL seconds while the data stays the same."""
    exclude = tuple(sorted(exclude))
    key = (_key(), exclude)
    with _lock:
        hit = _memo.get(exclude)
        if hit and hit[0] == key and time.time() - hit[1] < TTL:
            return hit[2]
    result = compute(exclude)
    with _lock:
        _memo[exclude] = (key, time.time(), result)
    return result


def company_grade(company, curved=True):
    g = all_grades().get(company.id)
    return g and g['grade' if curved else 'plain']
