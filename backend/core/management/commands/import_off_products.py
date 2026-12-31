"""Import products of one category from Open Food Facts (openfoodfacts.org), the open food product database.

Read, check, then publish. Reads every US product Open Food Facts files under --off-category, keeps those whose brand
we can tie to a company, and creates or updates one Product
per barcode with its taxonomy category (--taxonomy, a ProductCategory path), name, brand, photo and kind.
The company is the product's brand owner as Open Food Facts records it ("Mars, Incorporated") when that is one of
our companies (core.names), otherwise the owner of the brand name (BrandMapping, or a company of that name). The brand
owner comes first because brand names collide: Dove chocolate is Mars, Dove soap is Unilever.
Brands we cannot tie to a company are listed at the end, most products first, so their owners can be added.

Checks per product: a barcode of 8 to 14 digits, a name and a brand. Products are not claims: they are updated in
place.
Terms: data under the Open Database License, photos CC BY-SA (credited on the shop: views_shop.credit()).
Open Food Facts asks for at most 10 search requests a minute and a User-Agent naming the app.

usage: manage.py import_off_products --off-category chocolates \
         --taxonomy "Food, Beverages & Tobacco > Food Items > Candy & Chocolate > Chocolate" --kind chocolate
Run monthly per category (deploy/crontab).
"""
import collections
import re
import time

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.barcode_providers import USER_AGENT
from core.models import BrandMapping, Company, Product, ProductCategory
from core.names import name_key

SEARCH = 'https://us.openfoodfacts.org/cgi/search.pl'
PAGE_SIZE = 100
SECONDS_BETWEEN_SEARCHES = 7          # Open Food Facts: at most 10 searches a minute
SOURCE = 'open_food_facts'
RETRIES = 5                           # a busy server (429/503) is retried after 1, 2, 4, 8, 16 minutes


def norm(name):
    return re.sub(r'\s+', ' ', name.lower().replace('’', "'")).strip()


class Command(BaseCommand):
    help = 'Import one product category from Open Food Facts'

    def add_arguments(self, parser):
        parser.add_argument('--off-category', required=True, help="Open Food Facts category tag, e.g. chocolates")
        parser.add_argument('--taxonomy', required=True, help='ProductCategory path the products belong to')
        parser.add_argument('--kind', required=True, help="What the product is, for like-for-like swaps, e.g. chocolate")
        parser.add_argument('--max-pages', type=int, default=200)

    def handle(self, *args, off_category, taxonomy, kind, max_pages, **options):
        node = ProductCategory.objects.filter(path=taxonomy).first()
        if node is None:
            raise CommandError(f'No ProductCategory {taxonomy!r}; run import_product_taxonomy first')
        owners = {m.brand_name_normalized: m.company for m in BrandMapping.objects.select_related('company').order_by('confidence')}
        owners.update({norm(c.name): c for c in Company.objects.all() if norm(c.name) not in owners})
        by_key = {}
        for c in Company.objects.all():
            by_key.setdefault(name_key(c.name), []).append(c)
        companies_named = {k: cs[0] for k, cs in by_key.items() if len(cs) == 1 and len(k) >= 3}
        session = requests.Session()
        session.headers['User-Agent'] = USER_AGENT
        created = updated = 0
        unmatched, rejected = collections.Counter(), collections.Counter()
        for page in range(1, max_pages + 1):
            r = search(session, params={
                'action': 'process', 'json': 1, 'page': page, 'page_size': PAGE_SIZE,
                'tagtype_0': 'categories', 'tag_contains_0': 'contains', 'tag_0': off_category,
                'tagtype_1': 'countries', 'tag_contains_1': 'contains', 'tag_1': 'united-states',
                'fields': 'code,product_name,brands,brand_owner,image_front_url'})
            if r.status_code == 401:          # Open Food Facts does not serve anonymous searches this deep
                self.stdout.write(self.style.WARNING(f'page {page}: Open Food Facts answered 401; stopping here'))
                break
            r.raise_for_status()
            products = r.json().get('products', [])
            if not products:
                break
            with transaction.atomic():
                for p in products:
                    code, name = (p.get('code') or '').strip(), (p.get('product_name') or '').strip()
                    brands = [b.strip() for b in (p.get('brands') or '').split(',') if b.strip()]
                    problem = check(code, name, brands)
                    if problem:
                        rejected[problem] += 1
                        continue
                    owner = companies_named.get(name_key(p.get('brand_owner') or ''))
                    brand = next((b for b in brands if norm(b) in owners), None)
                    if owner is None and brand is None:
                        unmatched[brands[0]] += 1
                        continue
                    _, made = Product.objects.update_or_create(barcode=code, source=SOURCE, defaults={
                        'name': name[:300], 'brand_name': (brand or brands[0])[:200], 'company': owner or owners[norm(brand)],
                        'category': kind, 'product_type': kind, 'taxonomy': node,
                        'image_url': p.get('image_front_url') or None})
                    created += made
                    updated += not made
            self.stdout.write(f'page {page}: {len(products)} read; {created} created, {updated} updated so far')
        self.stdout.write(f'{off_category}: {created} products created, {updated} updated; rejected {dict(rejected)}')
        self.stdout.write('Brands with no company (products): ' + ', '.join(f'{b} ({n})' for b, n in unmatched.most_common(40)))


def search(session, params):
    for attempt in range(RETRIES + 1):
        time.sleep(SECONDS_BETWEEN_SEARCHES if attempt == 0 else 60 * 2 ** (attempt - 1))
        r = session.get(SEARCH, params=params, timeout=90)
        if r.status_code not in (429, 503) or attempt == RETRIES:
            return r


def check(code, name, brands):
    """Why a product cannot be imported; None when it can."""
    if not re.fullmatch(r'\d{8,14}', code):
        return 'no barcode'
    if not name:
        return 'no name'
    if not brands:
        return 'no brand'
    return None
