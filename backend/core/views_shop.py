"""GET /api/shop/: everything the Shopping for a Better World page needs, in the shape its data.json had.

Moved from https://github.com/CivicWorks/alonovo-shop design/build.py main(). Grades come from core/grading.py,
the same ones the Alonovo site and the scanner show. Best sellers from brands' own stores (bestsellers.jsonl) are
left out until their store terms are checked.
"""
import collections
import hashlib
import re

from django.core.cache import cache
from django.db import models
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .grading import CACHE_SECONDS as GRADES_CACHE_SECONDS, all_grades, data_version
from .models import BrandMapping, Claim, Company, CompanyValueSnapshot, Deal, Product, Value
from .serializers import ProductSerializer

KINDS = [  # words in the title or the store's own type -> kind, aisle
    (r'shampoo', 'shampoo', 'Hair'), (r'conditioner|detangle|scalp', 'hair care', 'Hair'),
    (r'deodorant', 'deodorant', 'Body'), (r'toothpaste', 'toothpaste', 'Body'), (r'body wash', 'body wash', 'Body'),
    (r'travel pack|daypack|tote', 'bags', 'Bags'), (r'mist|fragrance|glossier you', 'fragrance', 'Fragrance'),
    (r'baby|babe|bathtime', 'baby gifts', 'Baby'), (r'mascara', 'mascara', 'Makeup'),
    (r'conceal|undereye', 'concealer', 'Makeup'),
    (r'brow|blush|bronz|palette|powder|primer|foundation|tint|sponge|brush|lip |makeup|lifter|luminizer', 'makeup', 'Makeup'),
    (r'serum|essence|peel|repair\b.*serum|drying', 'serum', 'Skin'), (r'cleans|rice wash', 'face wash', 'Skin'),
    (r'scrub|exfoli|pads', 'face scrub', 'Skin'), (r'mask', 'face mask', 'Skin'),
    (r'room freshener', 'air freshener', 'Cleaning'), (r'kitchen basics|features collection', 'dish soap', 'Cleaning'),
    (r'earring', 'earrings', 'Jewelry'), (r'beanie|cap\b|hat\b', 'hats', 'Clothes'),
    (r't-shirt|shirt|jacket|hoodie|onesie', 'clothes', 'Clothes'), (r'\brug\b', 'rugs', 'Home'), (r'soap', 'soap', 'Body'),
    (r'candle', 'candles', 'Home'), (r'treats', 'dog treats', 'Pets'), (r'popcorn|munch', 'snacks', 'Snacks'),
    (r'cream|moistur|butter|balm|lotion|\boil\b|resilience|protector', 'moisturizer', 'Skin'),
]
CART = {'Beverages': ('drink mixes', 'Drinks'), 'Jewelry': ('jewelry', 'Jewelry'), 'Apparel': ('clothes', 'Clothes'),
        'Accessories': ('accessories', 'Clothes'), 'Home Décor': ('home', 'Home'), 'Beauty': ('bath', 'Body'),
        'Grocery & Gourmet Food': ('snacks', 'Snacks'), 'Pet Supplies': ('dog treats', 'Pets')}
AISLE = {'snacks': 'Snacks', 'beverages': 'Drinks', 'personal_care': 'Body', 'canned': 'Pantry', 'cleaning': 'Cleaning',
         'frozen': 'Frozen', 'condiments': 'Pantry', 'dairy': 'Dairy', 'meat': 'Meat', 'cereal': 'Pantry', 'toys': 'Toys',
         'paper': 'Cleaning', 'bread': 'Pantry', 'alcohol': 'Drinks', 'pet': 'Pets', 'headphones': 'Tech', 'wearables': 'Tech',
         'kitchen': 'Kitchen', 'tvs': 'Tech', 'streaming': 'Tech', 'gaming': 'Tech', 'phones': 'Tech', 'laptops': 'Tech',
         'footwear': 'Shoes', 'smart_home': 'Tech', 'apparel': 'Clothes', 'speakers': 'Tech', 'spreads': 'Pantry',
         'drinkware': 'Kitchen', 'cameras': 'Tech', 'computer_accessories': 'Tech', 'tablets': 'Tech',
         'home_appliances': 'Home', 'baby': 'Baby', 'batteries': 'Home', 'outdoor': 'Outdoor', 'computers': 'Tech',
         'chocolate': 'Chocolate'}
NOT_SHOWN = {'green_america_certified'}   # not shown here: its terms forbid copying the directory without written permission
                                          # (read 2026-12-30; ticket 005). Grades are the same as everywhere else.
NAMES = {'footwear': 'shoes', 'apparel': 'clothes'}


def kind(text, default):
    for pattern, name, aisle in KINDS:
        if re.search(pattern, text.lower()):
            return name, aisle
    return default


def credit(p):
    """Who took the photo and its license. A photo with neither is left out."""
    c, url = p['image_credit'], p['image_url'] or ''
    if c:
        return {'by': c['author'], 'li': c['license'], 'lu': c['license_url'], 'pg': c['page']}
    host = re.search(r'images\.(open\w+facts\.org)', url)
    if host:
        return {'by': 'Open Food Facts contributors', 'li': 'CC BY-SA 3.0', 'lu': 'https://creativecommons.org/licenses/by-sa/3.0/',
                'pg': f'https://world.{host[1]}/product/{p["barcode"]}' if p['barcode'] else f'https://world.{host[1]}'}


def money(x):
    try:
        return float(x) or None
    except (TypeError, ValueError):
        return None


def number(x):
    return None if x is None else int(x) if x == int(x) else float(x)


ICE_SHOWN = 6   # awards shown behind a company's ICE label, largest first


def ice_blocks():
    """Company URI -> what the page shows behind its ICE label.
    kind: direct (an F on ICE detention and deportation), indirect (ICE contracts), stores (other ICE findings).
    label: the finding's own text for direct and stores; paid: latest ICE contracts total; awards and quotes: the claims."""
    snaps = {}
    for s in CompanyValueSnapshot.objects.filter(value_id__in=('ice_detention', 'ice_contracts', 'ice_collaborator')).select_related('company'):
        snaps.setdefault(s.company.uri, {})[s.value_id] = s
    out = {}
    for uri, by in snaps.items():
        detention = by.get('ice_detention')
        if detention and detention.grade.startswith('F'):
            out[uri] = {'kind': 'direct', 'label': detention.display_text}
        elif 'ice_contracts' in by:
            out[uri] = {'kind': 'indirect'}
        elif 'ice_collaborator' in by:
            out[uri] = {'kind': 'stores', 'label': by['ice_collaborator'].display_text}
    for c in Claim.objects.filter(claim_type='ICE_CONTRACT', unit='USD', subject__in=out).order_by('created_at', 'id'):
        out[c.subject].update(since=c.effective_date.isoformat(), paid=max(number(c.amt), 0))   # latest total wins; net returns show as 0
    awards = {}
    for c in Claim.objects.filter(claim_type='ICE_AWARD', subject__in=out).order_by('created_at', 'id'):
        awards.setdefault(c.subject, {})[c.source_uri] = c                               # latest claim per award page
    for uri, pages in awards.items():
        out[uri]['awards'] = [{'to': c.object, 'usd': number(c.amt), 'what': c.statement, 'from': c.effective_date.isoformat(),
                               'until': c.end_date.isoformat() if c.end_date else '', 'url': c.source_uri}
                              for c in sorted(pages.values(), key=lambda c: c.amt, reverse=True)[:ICE_SHOWN]]
    for c in Claim.objects.filter(claim_type='ICE_NEWS', subject__in=out).order_by('effective_date', 'id'):
        out[c.subject].setdefault('quotes', []).append({'q': c.statement, 'by': c.author, 'on': c.effective_date.isoformat(),
                                                        'url': c.source_uri})
    return out


def build():
    grades = all_grades()
    values = {v.slug: v for v in Value.objects.published() if v.slug not in NOT_SHOWN}
    hidden = {v.name for v in Value.objects.filter(slug__in=NOT_SHOWN)}
    uris = {u for g in grades.values() for grp in g['groups'] for i in grp['i'] for u in i['u']}
    source = {c.uri: {'u': c.source_uri, 'on': c.effective_date.isoformat() if c.effective_date else ''}
              for c in Claim.objects.filter(uri__in=uris).exclude(source_uri='').only('uri', 'source_uri', 'effective_date')}

    def shown_groups(groups):
        out = []
        for g in groups:
            items = [{**i, 's': [source[u] for u in i['u'] if u in source]} for i in g['i'] if i['n'] not in hidden]   # s: the documents each finding was read from
            if items:
                out.append({**g, 'i': items})
        return out
    # companies with findings (as /api/companies/ lists them), and brands graded through their owner
    companies = list(Company.objects.filter(models.Q(value_snapshots__isnull=False) | models.Q(parent__isnull=False)).distinct())
    companies = [c for c in companies if c.value_snapshots.exists() or grades[c.id]['grade']]
    listed = {c.id for c in companies}
    by_name = {c.name: c.id for c in companies}
    ice = ice_blocks()
    brands = {}
    for b in BrandMapping.objects.select_related('company').order_by('-confidence', 'id'):   # most confident owner wins (US owner over owner abroad)
        if b.company.name in by_name:
            brands.setdefault(b.brand_name, by_name[b.company.name])

    items = []
    for p in ProductSerializer(Product.objects.select_related('company'), many=True).data:
        cat = p['category']
        items.append({'t': p['name'], 'b': p['brand_name'], 'c': p['company_id'],
                      'k': p['product_type'] or NAMES.get(cat, cat.replace('_', ' ')), 'a': AISLE.get(cat, 'Home'),
                      'p': money(p['typical_price']), 'm': p['image_url'] if credit(p) else None, 'cr': credit(p), 'r': 5, 'src': 'db'})
    seen = set()
    deals = Deal.objects.select_related('company', 'store').filter(models.Q(ends_at__isnull=True) | models.Q(ends_at__gte=timezone.now()))
    for d in deals:
        if d.title in seen:
            continue
        seen.add(d.title)
        k = kind(d.title, CART.get(d.category, ('home', 'Home')))
        items.append({'t': d.title, 'b': d.brand_name, 'c': None, 'k': k[0], 'a': k[1], 'p': money(d.price),
                      'm': d.image_url, 'u': d.affiliate_url or d.url, 'at': d.last_seen_at.isoformat()[:10], 'r': 4,
                      'l': [x for x in (d.attributes or {}).get('labels', []) if 'Magnet' not in x], 'src': 'maker'})
    for i, p in enumerate(items):
        p['id'] = i
    issues = collections.OrderedDict()
    for v in values.values():
        g = issues.setdefault(v.display_group or v.name, [])
        g.append({'n': v.name, 'd': v.description})
    out = {'companies': {c.id: {'n': c.name, 'k': c.ticker or c.id, 'g': grades[c.id]['grade'], 'p': grades[c.id]['plain'],
                                'c': grades[c.id]['category'], 'n2': grades[c.id]['peers'], 'v': shown_groups(grades[c.id]['groups']),
                                **({'o': c.parent_id} if c.parent_id in listed else {}),
                                **({'from': grades[c.id]['owner']} if grades[c.id]['owner'] else {}),
                                **({'ice': ice[c.uri]} if c.uri in ice else {})} for c in companies},
           'brands': brands, 'items': items, 'issues': issues}
    return out


CACHE_SECONDS = GRADES_CACHE_SECONDS   # never older than the grades /api/companies/ shows


@api_view(['GET'])
@permission_classes([AllowAny])
def shop_data(request):
    version = (data_version(), tuple(Product.objects.aggregate(m=models.Max('updated_at'), n=models.Count('id')).values()),
               Deal.objects.aggregate(m=models.Max('last_seen_at'))['m'], BrandMapping.objects.aggregate(m=models.Max('updated_at'))['m'])
    key = 'shop:' + hashlib.sha256(repr(version).encode()).hexdigest()
    return Response(cache.get_or_set(key, build, CACHE_SECONDS))
