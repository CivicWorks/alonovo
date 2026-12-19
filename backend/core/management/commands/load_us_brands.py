import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import BrandMapping, Company

DATA_FILE = Path(settings.BASE_DIR).parent / 'data' / 'us_brands_2026_12.csv'
SOURCE = 'us_brand_list_2026_12'

# Owner not confirmed for the US today (sold, or missing from the owner's brand page): left out
DOUBTFUL = {
    'simple', 'clear', 'love beauty and planet', 'lipton recipe secrets', 'nexxus', 'formula 409',
    'kc masterpiece', 'scoop away', 'sun bum', 'coola', 'george foreman', 'hot shot', 'black flag',
    'nexcare', 'futuro', 'college inn', 'kitchen basics', 'mielle', 'tula', 'ouai', 'first aid beauty',
    'lever 2000',
}

# Older 'manual' mappings whose owner has since changed (the new list maps them to the current owner)
STALE = [
    ('aveeno', 'Johnson & Johnson'), ('band-aid', 'Johnson & Johnson'), ('benadryl', 'Johnson & Johnson'),
    ('listerine', 'Johnson & Johnson'), ('neutrogena', 'Johnson & Johnson'), ('tylenol', 'Johnson & Johnson'),
    ('cheez-it', "Kellogg's"), ('eggo', "Kellogg's"), ('pop-tarts', "Kellogg's"), ('pringles', "Kellogg's"),
    ('planters', 'Kraft Heinz'), ('yoplait', 'General Mills'),
]

# Words in a note that mean the brand belongs to someone else in other countries
ABROAD = ('outside', 'elsewhere', 'other countries', 'in the uk', 'in europe', 'abroad', 'internationally')


class Command(BaseCommand):
    help = 'Load US brand names and their current parent companies (brand list of December 2026)'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        rows = list(csv.DictReader(DATA_FILE.open(encoding='utf-8')))
        companies = Company.objects.in_bulk({int(r['company_id']) for r in rows})
        created = updated = skipped = 0
        for r in rows:
            brand = r['brand'].strip()
            norm = brand.lower()
            company = companies.get(int(r['company_id']))
            if norm in DOUBTFUL or company is None or company.name != r['company']:
                skipped += 1
                continue
            role = 'differs outside the US' if any(w in r['note'].lower() for w in ABROAD) else 'brand owner'
            _, was_created = BrandMapping.objects.update_or_create(
                brand_name_normalized=norm, company=company,
                defaults={'brand_name': brand, 'source': SOURCE, 'confidence': 1.0, 'role': role},
            )
            created += was_created
            updated += not was_created

        removed = 0
        for norm, owner in STALE:
            removed += BrandMapping.objects.filter(brand_name_normalized=norm, company__name=owner).delete()[0]

        # Cheerios: General Mills in the US and Canada, Nestle (Cereal Partners Worldwide) elsewhere
        BrandMapping.objects.filter(brand_name_normalized='cheerios', company__name='Nestlé').update(
            role='owner outside the US and Canada', confidence=0.5)

        self.stdout.write(f'Brands: {created} created, {updated} updated, {skipped} skipped; {removed} stale removed; '
                          f'total mappings now {BrandMapping.objects.count()}')
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: rolled back.'))
