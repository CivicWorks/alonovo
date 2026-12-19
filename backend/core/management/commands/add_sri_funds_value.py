import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Claim, Company, Value, ScoringRule, CompanyValueSnapshot


VALUE_SLUG = 'sri_fund_holdings'
DATA_FILE = Path(settings.BASE_DIR).parent / 'data' / 'sri_funds_us_eu_2026.json'
N_US, N_EU = 11, 19
OBSERVED = {'US': date(2026, 12, 11), 'EU': date(2026, 12, 14)}

# Scale per Alice Tepper Marlin (email of 2026-12-15: about equal numbers of A and B): held by 6+ of
# the 11 US funds or 4+ of the 19 European funds = A; 4-5 of the 11 US funds = B; fewer = no snapshot
# (not being held is not a negative: funds also screen on financial criteria). 85 A / 100 B.
# European funds hold far fewer companies (about 35-55 each), hence the lower European count.
GRADES = {'A': 1.0, 'B': 0.6}


class Command(BaseCommand):
    help = "Add the 'Held by SRI funds' value from the holdings of 11 US and 19 European socially responsible funds"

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
                    "How many socially responsible (SRI/ESG) funds hold the company: 11 US mutual funds and "
                    "ETFs (official SEC Form N-PORT filings, July-September 2026) and 19 European funds from the "
                    "UK, France and the Netherlands (official holdings reports, 2024-2026). Held by 6 or more of "
                    "the 11 US funds, or 4 or more of the 19 European funds = A; 4 to 5 of the US funds = B. "
                    "US funds: " + ', '.join(f['name'] for f in funds.values() if f['region'] == 'US')
                    + ". European funds: " + ', '.join(f['name'] for f in funds.values() if f['region'] == 'EU')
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
            version=2,
            defaults={'config': {
                'type': 'label',
                'note': 'SRI funds holding the company: 6+ of 11 US funds (SEC N-PORT, Jul-Sep 2026) or 4+ of 19 European funds = A; 4-5 of 11 US = B',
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
                period = '2026q3' if fund['region'] == 'US' else fund['as_of']
                uri = f"urn:alonovo:sri_fund:{ticker}:{period}:{company.id}"
                claim_uris.append(uri)
                if Claim.objects.filter(uri=uri).exists():
                    continue
                Claim.objects.create(
                    uri=uri,
                    subject=company.uri,
                    claim_type='sri_fund_holding',
                    statement=(f"{fund['name']} ({ticker}) held {company.name} (listed as \"{held_as}\") "
                               f"as of {fund['as_of']}, per its SEC Form N-PORT filing."
                               if fund['region'] == 'US' else
                               f"{fund['name']} ({fund['manager']}, {fund['country']}) held {company.name} "
                               f"(listed as \"{held_as}\") as of {fund['as_of']}, per {fund['source_kind']}."),
                    label='held_by_sri_fund',
                    source_uri=fund['source'],
                    effective_date=date.fromisoformat(fund['as_of']),
                    date_observed=OBSERVED[fund['region']],
                    how_known='research',
                    author='alonovo-system',
                )
                counts['claims'] += 1

            grade = entry['grade']
            n_us, n_eu = entry['n_us'], entry['n_eu']
            parts = ([f'{n_us} of {N_US} US'] if n_us else []) + ([f'{n_eu} of {N_EU} European'] if n_eu else [])
            CompanyValueSnapshot.objects.update_or_create(
                company=company,
                value=value,
                defaults={
                    'score': GRADES[grade],
                    'grade': grade,
                    'claim_uris': claim_uris,
                    'highlight_on_card': grade == 'A',
                    'highlight_priority': 40,
                    'display_text': 'Held by ' + ' and '.join(parts) + ' SRI funds',
                    'display_icon': 'award',
                    'scoring_rule_version': 2,
                },
            )
            counts[grade] += 1

        self.stdout.write(f"Snapshots: {counts['A']} A, {counts['B']} B; new claims: {counts['claims']}")
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING('Dry run: rolled back.'))
        else:
            self.stdout.write(self.style.SUCCESS('Done.'))
