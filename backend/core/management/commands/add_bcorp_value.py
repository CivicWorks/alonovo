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
    # Added 2026-12-19 (Alice Tepper Marlin, email of 2026-12-15: certified B Corps = A).
    # Matched by company id. Parents with only a certified subsidiary (e.g. Unilever/Seventh
    # Generation) are not graded here; the subsidiary brand is.
    {
        'id': 30,
        'company': 'Danone',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/danone-group/',
        'statement': 'Danone Group (Danone SA) is a Certified B Corporation at group level since October 2025 (overall B Impact score 95.1, covering about 95% of sales). Danone USA, PBC has been certified since April 2018.',
        'effective_date': date(2025, 10, 1),
    },
    {
        'id': 296,
        'company': 'Seventh Generation',
        'source_uri': 'https://bcorporation.net/directory/seventh-generation',
        'statement': 'Seventh Generation is a Certified B Corporation (certified since May 2007; score 100.6; Unilever subsidiary).',
        'effective_date': date(2007, 5, 1),
    },
    {
        'id': 299,
        'company': "Tom's of Maine",
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/toms-of-maine/',
        'statement': "Tom's of Maine is a Certified B Corporation (certified since Mar 2019; 2023 score 87.6; Colgate-Palmolive subsidiary).",
        'effective_date': date(2019, 3, 1),
    },
    {
        'id': 372,
        'company': 'Stonyfield Farm',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/stonyfield-farm/',
        'statement': 'Lactalis US Yogurt, Inc. d/b/a Stonyfield Farm, Inc. is a Certified B Corporation (certified since Dec 2016; score 97.3; Lactalis subsidiary).',
        'effective_date': date(2016, 12, 1),
    },
    {
        'id': 439,
        'company': 'Horizon Organic',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/horizon-organic/',
        'statement': 'Horizon Organic Dairy, LLC is a Certified B Corporation (certified Aug 2024 (independent cert after Danone sold it to Platinum Equity); score 95.5; now d/b/a Horizon Family Brands).',
        'effective_date': date(2024, 8, 1),
    },
    {
        'id': 355,
        'company': 'Tillamook',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/tillamook-county-creamery-association/',
        'statement': 'Tillamook County Creamery Association is a Certified B Corporation (certified since Oct 2020; score 94.1).',
        'effective_date': date(2020, 10, 1),
    },
    {
        'id': 447,
        'company': 'Cabot Creamery',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/cabot-creamery-co-operative/',
        'statement': 'Cabot Creamery Cooperative is a Certified B Corporation (certified since Aug 2012; score 85.6 (Agri-Mark co-op brand)).',
        'effective_date': date(2012, 8, 1),
    },
    {
        'id': 395,
        'company': 'Vital Farms',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/vital-farms/',
        'statement': 'Vital Farms Inc. is a Certified B Corporation (certified since Dec 2015; score 98.6).',
        'effective_date': date(2015, 12, 1),
    },
    {
        'id': 410,
        'company': 'Vita Coco',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/the-vita-coco-company/',
        'statement': 'The Vita Coco Company is a Certified B Corporation (certified since Dec 2021; score 100.9).',
        'effective_date': date(2021, 12, 1),
    },
    {
        'id': 441,
        'company': "Nellie's Free Range",
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/pete-gerrys-organics-llc/',
        'statement': "Pete and Gerry's Organics, LLC is a Certified B Corporation (Nellie's Free Range is a Pete and Gerry's brand; certified since May 2013; score 90.4).",
        'effective_date': date(2013, 5, 1),
    },
    {
        'id': 438,
        'company': 'Alter Eco',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/alter-eco/',
        'statement': 'Alter Eco LLC is a Certified B Corporation (certified since Jan 2009; score 157.1).',
        'effective_date': date(2009, 1, 1),
    },
    {
        'id': 404,
        'company': "Amy's Kitchen",
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/amys-kitchen/',
        'statement': "Amy's Kitchen is a Certified B Corporation (certified since Sep 2020; score 107.5).",
        'effective_date': date(2020, 9, 1),
    },
    {
        'id': 407,
        'company': 'Chosen Foods',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/chosen-foods/',
        'statement': 'Chosen Foods is a Certified B Corporation (certified since Apr 2024; score 80.5).',
        'effective_date': date(2024, 4, 1),
    },
    # Added 2026-12-23 (Alice's list of 2026-12-21). The companies are created by add_green_america_value.
    {
        'company': 'Avocado Green Mattress',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/avocado-green-brands/',
        'statement': 'Avocado Green Brands is a Certified B Corporation (certified since May 2024; score 113.9).',
        'effective_date': date(2024, 5, 1),
        'date_observed': date(2026, 12, 23),
    },
    {
        'company': 'Numi Organic Tea',
        'source_uri': 'https://www.bcorporation.net/en-us/find-a-b-corp/company/numi-organic-tea/',
        'statement': 'Numi is a Certified B Corporation (certified since December 2007; score 120.3).',
        'effective_date': date(2007, 12, 1),
        'date_observed': date(2026, 12, 23),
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
            if 'id' in entry:
                matches = list(Company.objects.filter(id=entry['id'], name=entry['company']))
            else:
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
                    date_observed=entry.get('date_observed', date(2026, 11, 11) if 'id' not in entry else date(2026, 12, 19)),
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
