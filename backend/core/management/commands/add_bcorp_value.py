from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Claim, Company, Value, ScoringRule, CompanyValueSnapshot, CompanyBadge


VALUE_SLUG = 'b_corp_certified'
BADGE_LABEL = 'Certified B Corp'

# Only companies listed in B Lab's public directory (Find a B Corp).
# Being absent from this list is not a negative: such companies get no snapshot.
# Checked 2026-11-11. Add more as they are verified against the directory.
B_CORPS = [
    {
        'company': 'Patagonia',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/patagonia-inc/',
        'statement': 'Patagonia, Inc. is a Certified B Corporation (certified since December 2011).',
        'effective_date': date(2011, 12, 1),
    },
    {
        'company': 'Fairphone',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/fairphone/',
        'statement': 'Fairphone is a Certified B Corporation (overall B Impact Score 136.8).',
        'effective_date': None,
    },
    {
        'company': 'Carhartt',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/carhartt-inc-developed-market/',
        'statement': 'Carhartt, Inc. is a Certified B Corporation (certified since April 2026, overall B Impact Score 81.2).',
        'effective_date': date(2026, 4, 1),
    },
]


class Command(BaseCommand):
    help = "Add the 'Certified B Corporation' value and grade companies listed in B Lab's directory A"

    @transaction.atomic
    def handle(self, *args, **options):
        value, created = Value.objects.update_or_create(
            slug=VALUE_SLUG,
            defaults={
                'name': 'Certified B Corporation',
                'description': (
                    "Company is a Certified B Corporation, listed in B Lab's public directory "
                    "(bcorporation.net). B Lab certifies companies that meet its standards for "
                    "social and environmental performance, accountability and transparency."
                ),
                'value_type': 'label',
                'is_fixed': False,
                'is_disqualifying': False,
                'min_weight': 0,
                'display_group': '',
                'display_group_order': 13,
                'card_display_template': 'Certified B Corp',
                'card_icon': 'award',
            },
        )
        self.stdout.write(f"{'Created' if created else 'Updated'} Value: {VALUE_SLUG}")

        _, created = ScoringRule.objects.update_or_create(
            value=value,
            version=1,
            defaults={'config': {
                'type': 'label_map',
                'labels': {'b_corp_certified': {'grade': 'A', 'score': 1.0}},
            }},
        )
        self.stdout.write(f"ScoringRule v1 {'created' if created else 'updated'}")

        for entry in B_CORPS:
            matches = list(Company.objects.filter(name=entry['company']))
            if len(matches) != 1:
                self.stdout.write(self.style.WARNING(
                    f"  Skipping {entry['company']}: {len(matches)} companies with that name"))
                continue
            company = matches[0]

            claim_uri = f"urn:alonovo:b_corp:{company.id}"
            if not Claim.objects.filter(uri=claim_uri).exists():
                Claim.objects.create(
                    uri=claim_uri,
                    subject=company.uri,
                    claim_type='b_corp_certified',
                    statement=entry['statement'],
                    label='b_corp_certified',
                    source_uri=entry['source_uri'],
                    effective_date=entry['effective_date'],
                    date_observed=date(2026, 11, 11),
                    how_known='research',
                    author='alonovo-system',
                )

            _, created = CompanyValueSnapshot.objects.update_or_create(
                company=company,
                value=value,
                defaults={
                    'score': 1.0,
                    'grade': 'A',
                    'claim_uris': [claim_uri],
                    'highlight_on_card': True,
                    'highlight_priority': 50,
                    'display_text': 'Certified B Corp',
                    'display_icon': 'award',
                    'scoring_rule_version': 1,
                },
            )
            CompanyBadge.objects.get_or_create(
                company=company,
                label=BADGE_LABEL,
                defaults={
                    'badge_type': 'positive',
                    'value': value,
                    'source_claim_uri': claim_uri,
                    'priority': 50,
                },
            )
            self.stdout.write(f"  {'Created' if created else 'Updated'} {company.name}: A")

        self.stdout.write(self.style.SUCCESS("Done."))
