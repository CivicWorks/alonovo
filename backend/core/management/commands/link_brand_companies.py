"""Link brands that are companies in their own right to their owners.

A brand can be both a brand of another company (BrandMapping: Tom's of Maine -> Colgate-Palmolive) and a company
with its own record and findings (Company "Tom's of Maine": cruelty-free, B Corp). For each such brand:
- the brand's company gets its owner as parent (Company.parent), unless a parent is already set
- the brand mapping points to the brand's own company, so search and the scanner find its own grade
- the brand's products move to the brand's own company
Grades then follow ownership in core/grading.py: a brand with enough findings of its own shows its own grade,
otherwise its owner's.

Safe to run again. Run after every brand import (load_us_brands, map_brand_owners, seed_brand_mappings).
usage: manage.py link_brand_companies [--dry-run]
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import BrandMapping, Company, Product


class DryRun(Exception):
    pass


class Command(BaseCommand):
    help = "Link brands that are companies in their own right to their owners"

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change, then roll back')

    def handle(self, *args, dry_run=False, **options):
        try:
            with transaction.atomic():
                self.link()
                if dry_run:
                    raise DryRun
        except DryRun:
            self.stdout.write(self.style.WARNING('Dry run: rolled back'))

    def link(self):
        by_name = {}
        for c in Company.objects.all():
            by_name.setdefault(c.name.lower().strip(), c)
        parents = mappings = products = 0
        for m in BrandMapping.objects.select_related('company').order_by('-confidence', 'id'):
            brand = by_name.get(m.brand_name_normalized)
            if brand is None or brand.id == m.company_id:
                continue
            owner = m.company
            if owner.parent_id == brand.id:          # the mapping runs the other way round; leave it
                continue
            if brand.parent_id is None:
                brand.parent = owner
                brand.save(update_fields=['parent', 'updated_at'])
                parents += 1
            moved = Product.objects.filter(brand_name__iexact=m.brand_name, company=owner).update(company=brand)
            products += moved
            if not BrandMapping.objects.filter(brand_name_normalized=m.brand_name_normalized, company=brand).exists():
                m.company = brand
                m.save(update_fields=['company', 'updated_at'])
                mappings += 1
            self.stdout.write(f'{m.brand_name}: owned by {brand.parent.name if brand.parent else owner.name}; {moved} products moved')
        self.stdout.write(f'Owners set: {parents}, brand mappings pointed to the brand: {mappings}, products moved: {products}')
