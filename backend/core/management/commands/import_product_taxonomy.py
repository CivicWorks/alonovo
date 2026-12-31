"""Load the product taxonomy: Google's product taxonomy (about 5,600 categories, from Google's own file), plus our own
subcategories where Google's are too coarse (OWN below).

Read, check, then publish: the file must parse into a tree (every parent present) and keep every category we already
have (Google removes nothing between versions; a missing id stops the import). Safe to run again.
usage: manage.py import_product_taxonomy
"""
import re

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.barcode_providers import USER_AGENT
from core.models import ProductCategory

GOOGLE = 'https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt'
# Our subcategories: (id, path). Each parent path must exist. Ids from ProductCategory.OWN_ID_START.
OWN = [
    (1_000_001, 'Food, Beverages & Tobacco > Food Items > Candy & Chocolate > Chocolate'),
    (1_000_002, 'Food, Beverages & Tobacco > Food Items > Candy & Chocolate > Candy'),
    (1_000_003, 'Food, Beverages & Tobacco > Food Items > Candy & Chocolate > Chewing Gum'),
]


class Command(BaseCommand):
    help = "Load Google's product taxonomy and our own subcategories into ProductCategory"

    def handle(self, *args, **options):
        r = requests.get(GOOGLE, headers={'User-Agent': USER_AGENT}, timeout=60)
        r.raise_for_status()
        rows = []
        for line in r.text.splitlines():
            m = re.match(r'^(\d+) - (.+)$', line.strip())
            if m:
                rows.append((int(m.group(1)), m.group(2).strip(), 'google_product_taxonomy'))
        rows += [(i, path, 'alonovo') for i, path in OWN]
        by_path = {path: i for i, path, _ in rows}
        problems = [f'{path}: parent missing' for _, path, _ in rows if ' > ' in path and path.rsplit(' > ', 1)[0] not in by_path]
        gone = set(ProductCategory.objects.values_list('id', flat=True)) - {i for i, _, _ in rows}
        if gone:
            problems.append(f'{len(gone)} categories we have are no longer in the file, e.g. {sorted(gone)[:5]}')
        if len(rows) < 5000:
            problems.append(f'only {len(rows)} categories read')
        if problems:
            raise CommandError('Not published: ' + '; '.join(problems[:10]))
        with transaction.atomic():
            for i, path, source in sorted(rows, key=lambda r: r[1].count(' > ')):   # parents first
                parent = by_path.get(path.rsplit(' > ', 1)[0]) if ' > ' in path else None
                ProductCategory.objects.update_or_create(id=i, defaults={
                    'name': path.rsplit(' > ', 1)[-1], 'path': path, 'parent_id': parent,
                    'depth': path.count(' > ') + 1, 'source': source})
        self.stdout.write(f'Product taxonomy: {len(rows)} categories ({len(OWN)} our own)')
