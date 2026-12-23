from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Claim, Company, Value, ScoringRule, CompanyValueSnapshot, CompanyBadge


VALUE_SLUG = 'green_america_certified'
LABEL = 'Green America Certified'
CHECKED = date(2026, 12, 23)
PROFILE = 'https://www.greenbusinessnetwork.org/directory#!biz/id/'
COMPANY_URI = 'https://alonovo.cooperation.org/company/'

# Alice Tepper Marlin, email of 2026-12-21 ("Additions to our highly rated brands").
# Only businesses found in Green America's member directory on 2026-12-23. The directory says
# "All businesses listed have earned Green America's Green Business Certification."
# Being absent from this list is not a negative: such companies get no snapshot.
# (name, slug, sector, website, directory profile id)
CERTIFIED = [
    ('Naturepedic', 'naturepedic', 'Consumer Goods', 'https://www.naturepedic.com', '673e67c454150f20d701d720'),
    ('White Lotus Home', 'white-lotus-home', 'Consumer Goods', 'https://www.whitelotushome.com', '673e67c054150f20d701d5f6'),
    ('SAMINA Sleep', 'samina-sleep', 'Consumer Goods', 'https://saminasleep.com', '673e67c754150f20d701d820'),
    ('Scrub and Throw', 'scrub-and-throw', 'Consumer Goods', 'https://www.scrubandthrow.com', '6a958781bf0ed46d730cbd22'),
    ('The Good Home Company', 'the-good-home-company', 'Consumer Goods', 'https://goodhomestore.com', '673e67c154150f20d701d609'),
    ('KOL Foods', 'kol-foods', 'Food Manufacturing', 'https://www.kolfoods.com', '673e67c254150f20d701d68a'),
    ('Sympatico Clothing', 'sympatico-clothing', 'Apparel', 'https://www.sympaticoclothing.com', '673e67ca54150f20d701d8e2'),
    ('OOLOOP', 'ooloop', 'Apparel', 'https://www.ooloop.co', '673e67bf54150f20d701d59a'),
    ('Organic Cotton Plus', 'organic-cotton-plus', 'Apparel', 'https://www.organiccottonplus.com', '673e67c054150f20d701d5d0'),
    ('Econscious', 'econscious', 'Apparel', 'https://www.econscious.net', '673e67c954150f20d701d88f'),
    ('Kasper Organics', 'kasper-organics', 'Apparel', 'https://www.kasperorganics.com', '673e67cc54150f20d701d988'),
    ('Aid Through Trade', 'aid-through-trade', 'Apparel', 'https://www.aidthroughtrade.com', '673e67c254150f20d701d696'),
    ('WorldFinds', 'worldfinds', 'Apparel', 'https://www.worldfinds.com', '673e67c554150f20d701d77d'),
    ('SERRV', 'serrv', 'Consumer Goods', 'https://www.serrv.org', '673e67c554150f20d701d755'),
    ('Mayan Hands', 'mayan-hands', 'Consumer Goods', 'https://www.mayanhands.org', '673e67c154150f20d701d625'),
    ('AltaadiR', 'altaadir', 'Consumer Goods', 'https://www.altaadir.com', '6878580fc13b9c8bac0948ae'),
    ('One Love Organics', 'one-love-organics', 'Consumer Goods', 'https://www.oneloveorganics.com', '673e67c354150f20d701d6db'),
    ('Taos Herb Co.', 'taos-herb-co', 'Consumer Goods', 'https://www.taosherb.com', '673e67c754150f20d701d808'),
    ('Wondercide', 'wondercide', 'Consumer Goods', 'https://www.wondercide.com', '673e67c654150f20d701d7bd'),
    ('Sea Green Natural Cleaning', 'sea-green-natural-cleaning', 'Services', 'https://seagreennaturalcleaning.com', '69c0319c83d89428c7090544'),
    ('SUPPLY Bulk Foods', 'supply-bulk-foods', 'Retail', 'https://supplybulkfoods.com', '67db3b0ff804f294e9056391'),
    ('Takoma Park Silver Spring Co-op', 'takoma-park-silver-spring-co-op', 'Retail', 'https://www.tpss.coop', '673e67c254150f20d701d68e'),
    ('Self-Help Credit Union', 'self-help-credit-union', 'Banking', 'https://www.self-help.org', '673e67cb54150f20d701d946'),
    ('Natural Investments', 'natural-investments', 'Financials', 'https://www.naturalinvestments.com', '673e67c954150f20d701d8b4'),
    ('Veris Wealth Partners', 'veris-wealth-partners', 'Financials', 'https://www.veriswp.com', '673e67cb54150f20d701d928'),
    ('Zevin Asset Management', 'zevin-asset-management', 'Financials', 'https://www.zevin.com', '673e67bf54150f20d701d59f'),
]

# On Alice's list, not in the Green America directory, but Certified B Corps. Only the company
# is created here; the grade comes from add_bcorp_value.
B_CORP_ONLY = [
    ('Avocado Green Mattress', 'avocado-green-mattress', 'Consumer Goods', 'https://www.avocadogreenmattress.com'),
    ('Numi Organic Tea', 'numi-organic-tea', 'Beverages', 'https://numitea.com'),
]


class Command(BaseCommand):
    help = "Add the 'Green America Certified' value and the businesses from Alice's list verified in its directory (A)"

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Do everything, then roll back')

    def company(self, name, slug, sector, website):
        company, created = Company.objects.get_or_create(
            uri=COMPANY_URI + slug,
            defaults={'name': name, 'ticker': '', 'sector': sector, 'website': website},
        )
        return company, created

    @transaction.atomic
    def handle(self, *args, **options):
        value, _ = Value.objects.update_or_create(
            slug=VALUE_SLUG,
            defaults={
                'name': LABEL,
                'description': (
                    "Business is listed in Green America's Green Business Network directory "
                    "(greenbusinessnetwork.org/directory), where every listed business has earned "
                    "Green America's Green Business Certification. Not being listed is not counted "
                    "against a company."
                ),
                'value_type': 'label',
                'is_fixed': False,
                'is_disqualifying': False,
                'min_weight': 0,
                'display_group': '',
                'display_group_order': 15,
                'card_display_template': LABEL,
                'card_icon': 'award',
            },
        )
        ScoringRule.objects.update_or_create(
            value=value, version=1,
            defaults={'config': {
                'type': 'label_map',
                'labels': {VALUE_SLUG: {'grade': 'A', 'score': 1.0}},
            }},
        )

        new = 0
        for name, slug, sector, website, uid in CERTIFIED:
            company, created = self.company(name, slug, sector, website)
            new += created
            claim_uri = f'urn:alonovo:green_america:{company.id}'
            if not Claim.objects.filter(uri=claim_uri).exists():
                Claim.objects.create(
                    uri=claim_uri,
                    subject=company.uri,
                    claim_type=VALUE_SLUG,
                    statement=(f"{name} is listed in Green America's Green Business Network directory "
                               f"of certified businesses (checked December 23, 2026)."),
                    label=VALUE_SLUG,
                    source_uri=PROFILE + uid,
                    date_observed=CHECKED,
                    how_known='research',
                    author='alonovo-system',
                )
            CompanyValueSnapshot.objects.update_or_create(
                company=company, value=value,
                defaults={
                    'score': 1.0,
                    'grade': 'A',
                    'claim_uris': [claim_uri],
                    'highlight_on_card': True,
                    'highlight_priority': 50,
                    'display_text': LABEL,
                    'display_icon': 'award',
                    'scoring_rule_version': 1,
                },
            )
            CompanyBadge.objects.get_or_create(
                company=company, label=LABEL,
                defaults={'badge_type': 'positive', 'value': value,
                          'source_claim_uri': claim_uri, 'priority': 50},
            )
            self.stdout.write(f"  {'New' if created else 'Existing'} {name}: A")

        for row in B_CORP_ONLY:
            _, created = self.company(*row)
            new += created
            self.stdout.write(f"  {'New' if created else 'Existing'} {row[0]}: graded by add_bcorp_value")

        self.stdout.write(self.style.SUCCESS(f'{new} new companies, {len(CERTIFIED)} certified'))
        if options['dry_run']:
            transaction.set_rollback(True)
            self.stdout.write('Dry run: rolled back.')
