"""Load the Cause-Cart products read by crawl_cause_cart into Deal, source cause_cart.

Each product becomes one Deal at store Cause-Cart: the seller as brand, the store's department, its price
and link, its referral link (affiliate_url), and the whole record in attributes along with the cause and impact pages that list it
(attributes['labels'], e.g. Women-Owned). The store lists some products at two addresses; the first one
read is kept. A product shown under a cause or impact page takes the department of other products at the
same address path. Products no longer in the file are ended. Rerun after every
crawl; existing rows are updated in place.

Usage:
    python manage.py load_cause_cart
"""
import json
import os
import re
from urllib.parse import urlparse
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.management.commands.crawl_cause_cart import LISTINGS_FILE, OUTPUT_FILE
from core.models import Deal

SOURCE = 'cause_cart'
STORE_NAME = 'Cause-Cart'
# Referral tag Cause-Cart uses to find orders that came from Alonovo (their referral plan, 2026-10-29)
REFERRAL = 'utm_source=alonovo&utm_medium=referral'


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def price(value):
    try:
        return Decimal(value) if value not in (None, '') else None
    except InvalidOperation:
        return None


def section(url):
    return urlparse(url).path.strip('/').split('/')[0]


class Command(BaseCommand):
    help = 'Load data/cause_cart_products.jsonl into Deal (source cause_cart)'

    def handle(self, *args, **opts):
        labels, listing_names = {}, set()
        for row in read_jsonl(LISTINGS_FILE):
            name = re.sub(r'\s+-\s+page \d+$', '', row.get('name') or '')
            if name:
                labels.setdefault(row['url'], set()).add(name)
                listing_names.add(name)

        def is_listing(crumb):
            return crumb in listing_names or crumb.upper().startswith('SHOP BY')

        rows = read_jsonl(OUTPUT_FILE)
        products, seen = [], set()
        for p in rows:
            key = (p.get('seller'), p.get('sku') or p['url'])
            if key not in seen:
                seen.add(key)
                products.append(p)
        # Learned from every row read, including duplicates dropped above (the store lists some products
        # twice, e.g. under beauty/ and movies-and-tv/), so the department isn't lost with the duplicate
        departments = {}
        for p in rows:
            crumbs = p.get('categories') or []
            if crumbs and not is_listing(crumbs[0]):
                departments.setdefault(section(p['url']), crumbs[0])
        now = timezone.now()
        for p in products:
            crumbs = p.get('categories') or []
            causes = {c for c in crumbs if is_listing(c) and not c.upper().startswith('SHOP BY')}
            department = crumbs[0] if crumbs and not is_listing(crumbs[0]) else departments.get(section(p['url']), '')
            record = dict(p, labels=sorted(labels.get(p['url'], set()) | causes))
            Deal.objects.update_or_create(source=SOURCE, source_id=p['url'], defaults={
                'title': p['name'][:500],
                'brand_name': p.get('seller', '')[:200],
                'store_name': STORE_NAME,
                'category': department[:100],
                'price': price(p.get('price')),
                'regular_price': None,
                'currency': p.get('currency') or 'USD',
                'url': p['url'],
                'affiliate_url': p['url'] + ('&' if '?' in p['url'] else '?') + REFERRAL,
                'image_url': p.get('image_url') or '',
                'attributes': record,
                'ends_at': None,
                'last_seen_at': parse_datetime(p['read_at']) or now,
            })
        ended = Deal.objects.filter(source=SOURCE, ends_at__isnull=True) \
            .exclude(source_id__in=[p['url'] for p in products]).update(ends_at=now)
        self.stdout.write(f'{len(products)} Cause-Cart products loaded, {ended} ended')
