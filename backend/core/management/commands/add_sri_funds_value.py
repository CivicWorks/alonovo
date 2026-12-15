import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Claim, Company, Value, ScoringRule, CompanyValueSnapshot


VALUE_SLUG = 'sri_fund_holdings'
DATA_FILE = Path(settings.BASE_DIR).parent / 'data' / 'sri_us_funds_2026q3.json'
N_FUNDS = 11
OBSERVED = date(2026, 12, 11)

# Scale approved by Alice Tepper Marlin (email of 2026-12-12): held by 7+ of the 11 funds = A,
# 4-6 = B, fewer = no snapshot (not being held is not a negative: funds also screen on stock price).
GRADES = {'A': 1.0, 'B': 0.6}


class Command(BaseCommand):
    help = "Add the 'Held by SRI funds' value from SEC N-PORT holdings of 11 US socially responsible funds"

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change, then roll back')

    @transaction.atomic
    def handle(self, *args, **options):
        data = json.loads(DATA_FILE.read_text())
        funds = data['funds']

        value, created = Value.objects.update_or_create(
            slug=VALUE_SLUG,
            defaults={
                'name': 'Held by SRI funds',
                'description': (
                    "How many of 11 US socially responsible (SRI/ESG) mutual funds and ETFs hold the "
                    "company, from their official SEC Form N-PORT holdings filings (July-September 2026). "
                    "Held by 7 or more = A, 4 to 6 = B. Funds: " + ', '.join(f['name'] for f in funds.values())
                    + ". Funds also screen on financial criteria, so not being held is not counted against a company."
                ),
                'value_type': 'label',
                'is_fixed': False,
                'is_disqualifying': False,
                'min_weight': 0,
                'display_group': '',
                'display_group_order': 14,
                'card_display_template': 'Held by SRI funds',
                'card_icon': 'award',
            },
        )
        self.stdout.write(f"{'Created' if created else 'Updated'} Value: {VALUE_SLUG}")

        ScoringRule.objects.update_or_create(
            value=value,
            version=1,
            defaults={'config': {
                'type': 'label',
                'note': 'Count of 11 US SRI funds holding the company (SEC N-PORT, Jul-Sep 2026): 7+ = A, 4-6 = B',
                'mapping': {g: {'grade': g, 'score': s} for g, s in GRADES.items()},
            }},
        )

        counts = {'A': 0, 'B': 0, 'claims': 0}
        for entry in data['companies']:
            company = Company.objects.filter(id=entry['id']).first()
            if company is None or company.name != entry['name']:
                self.stdout.write(self.style.WARNING(
                    f"  Skipping {entry['name']} (id {entry['id']}): not found or renamed"))
                continue

            claim_uris = []
            for ticker, held_as in sorted(entry['held_as'].items()):
                fund = funds[ticker]
                uri = f"urn:alonovo:sri_fund:{ticker}:2026q3:{company.id}"
                claim_uris.append(uri)
                if Claim.objects.filter(uri=uri).exists():
                    continue
                Claim.objects.create(
                    uri=uri,
                    subject=company.uri,
                    claim_type='sri_fund_holding',
                    statement=(f"{fund['name']} ({ticker}) held {company.name} (listed as \"{held_as}\") "
                               f"as of {fund['as_of']}, per its SEC Form N-PORT filing."),
                    label='held_by_sri_fund',
                    source_uri=fund['filing'],
                    effective_date=date.fromisoformat(fund['as_of']),
                    date_observed=OBSERVED,
                    how_known='research',
                    author='alonovo-system',
                )
                counts['claims'] += 1

            grade = entry['grade']
            n = entry['n_funds']
            CompanyValueSnapshot.objects.update_or_create(
                company=company,
                value=value,
                defaults={
                    'score': GRADES[grade],
                    'grade': grade,
                    'claim_uris': claim_uris,
                    'highlight_on_card': grade == 'A',
                    'highlight_priority': 40,
                    'display_text': f'Held by {n} of {N_FUNDS} SRI funds',
                    'display_icon': 'award',
                    'scoring_rule_version': 1,
                },
            )
            counts[grade] += 1

        self.stdout.write(f"Snapshots: {counts['A']} A, {counts['B']} B; new claims: {counts['claims']}")
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: rolled back.'))
        else:
            self.stdout.write(self.style.SUCCESS('Done.'))
