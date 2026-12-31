"""Moves the data the Shopping for a Better World design kept in its own files into this database (Taiga story 51).

From https://github.com/CivicWorks/alonovo-shop design/, copied to data/ice/:
  ice.json       ICE contracts from usaspending.gov (collected by design/ice.py), one claim per award, linked to the award
  ice_news.json  news reports on Avelo and Target, one claim per quote, linked to the story
Each company with either also gets an ICE_ROLE claim: label direct (runs detention or deportation: an F overall),
indirect (sells ICE something else: averaged in) or stores (ICE at its stores, from news). The ICE contracts grade
is set from the total paid since 2024-10-01, with the existing ice_contracts scoring rule.

Also: every company gets a category (core/grading.py CATEGORY and SECTOR), Low-Wage 100 moves inside
Worker Rights, and tobacco is no longer an automatic F.

Safe to run again: claims that exist are skipped (claims are never edited), the rest is set to the same values.
usage: manage.py load_shop_data [--dry-run]
"""
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from core import grading
from core.grading import category_for
from core.models import Claim, Company, CompanyValueSnapshot, ScoringRule, Value

DATA = Path(settings.BASE_DIR).parent / 'data' / 'ice'
SPENDING_API = 'https://api.usaspending.gov/api/v2/search/spending_by_award/'
ICE_VALUES = ('ice_contracts', 'ice_detention', 'ice_collaborator')


class DryRun(Exception):
    pass


class Command(BaseCommand):
    help = __doc__.split('\n')[0]

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change, then roll back')

    def handle(self, *args, dry_run=False, **options):
        try:
            with transaction.atomic():
                self.values()
                self.categories()
                self.ice()
                if dry_run:
                    raise DryRun
        except DryRun:
            self.stdout.write(self.style.WARNING('Dry run: rolled back'))

    def say(self, text):
        self.stdout.write(text)

    def values(self):
        n = Value.objects.filter(slug='low_wage_100').exclude(display_group='Worker Rights').update(
            display_group='Worker Rights', display_group_order=1)
        self.say(f'Low-Wage 100 moved inside Worker Rights: {n}')
        n = Value.objects.filter(slug='tobacco_products', is_disqualifying=True).update(is_disqualifying=False)
        self.say(f'Tobacco no longer an automatic F: {n}')

    def categories(self):
        changed = 0
        for c in Company.objects.all():
            cat = category_for(c.name, c.sector)
            if cat != c.category:
                Company.objects.filter(pk=c.pk).update(category=cat)
                changed += 1
        self.say(f'Categories set: {changed}')
        none = [c.name for c in Company.objects.filter(category__isnull=True).prefetch_related('value_snapshots')
                if grading.raw(grading.groups(c.value_snapshots.all(), {v.slug: v for v in Value.objects.all()}, False)) is not None]
        if none:
            self.say(f'Companies with an overall grade but no category, graded without a curve ({len(none)}): {", ".join(sorted(none))}')

    def claim(self, **fields):
        if Claim.objects.filter(uri=fields['uri']).exists():
            return fields['uri'], False
        Claim.objects.create(date_observed=date.today(), curator='alonovo-shop design/', **fields)
        return fields['uri'], True

    def ice(self):
        contracts = json.loads((DATA / 'ice.json').read_text())
        news = json.loads((DATA / 'ice_news.json').read_text())
        rule = ScoringRule.objects.filter(value_id='ice_contracts').order_by('-version').first()
        made = 0
        for name, entry in {**contracts, **news}.items():
            company = Company.objects.filter(name=name).first()
            if company is None:
                raise CommandError(f'In the ICE data but not a company: {name}')
            slug, kind = slugify(name), entry['kind']
            uris = []
            for w in entry.get('awards', []):
                uri, new = self.claim(
                    uri='urn:usaspending:award:' + w['url'].rstrip('/').split('/award/')[1], subject=company.uri,
                    object=w['to'], claim_type='ICE_AWARD', statement=w['what'], amt=Decimal(str(w['usd'])), unit='USD',
                    effective_date=w['from'], source_uri=w['url'], how_known='federal_spending_data', label=kind,
                    author='U.S. Immigration and Customs Enforcement, via usaspending.gov', proof={'period_end': w['until']})
                uris.append(uri)
                made += new
            for q in entry.get('quotes', []):
                uri, new = self.claim(
                    uri=f"urn:alonovo:ice-news:{slug}:{q['on']}:{hashlib.sha256(q['url'].encode()).hexdigest()[:8]}",
                    subject=company.uri, claim_type='ICE_NEWS', statement=q['q'], author=q['by'], effective_date=q['on'],
                    source_uri=q['url'], how_known='news_report', label=kind)
                uris.append(uri)
                made += new
            paid = entry.get('paid')
            role, new = self.claim(
                uri=f'urn:alonovo:2026-12-31:{slug}:ice-role', subject=company.uri, claim_type='ICE_ROLE', label=kind,
                statement=entry.get('label', ''), amt=Decimal(str(paid)) if paid is not None else None,
                unit='USD' if paid is not None else '', effective_date=entry.get('since'),
                source_uri=SPENDING_API if 'awards' in entry else entry['quotes'][0]['url'],
                how_known='federal_spending_data' if 'awards' in entry else 'news_report')
            made += new

            if paid and paid > 0:
                grade, score = threshold_inverse(rule.config['thresholds'], paid / 1e6)
                CompanyValueSnapshot.objects.update_or_create(company=company, value_id='ice_contracts', defaults={
                    'score': score, 'grade': grade, 'claim_uris': uris + [role], 'highlight_on_card': True,
                    'display_text': f'ICE contracts: ${paid / 1e6:.2f}M since Oct 2024', 'display_icon': 'warning',
                    'scoring_rule_version': rule.version})
                self.say(f'  {name}: ICE contracts {grade} ({score}), ${paid:,.0f}, {kind}')
            else:
                self.say(f'  {name}: {kind}, no ICE contracts grade set (paid: {paid})')
            # other ICE findings that only link to a home page now lead with the exact contracts or stories
            for s in CompanyValueSnapshot.objects.filter(company=company, value_id__in=ICE_VALUES).exclude(value_id='ice_contracts'):
                first = Claim.objects.filter(uri__in=s.claim_uris).first()
                if first and urlparse(first.source_uri).path in ('', '/') and uris and s.claim_uris[:len(uris)] != uris:
                    s.claim_uris = uris + [u for u in s.claim_uris if u not in uris]
                    s.save(update_fields=['claim_uris'])
                    self.say(f'  {name}: {s.value_id} now links to {len(uris)} contracts or stories')
        self.say(f'ICE claims added: {made}')


def threshold_inverse(thresholds, value):
    """Higher value = worse grade (same as import_initial_data)."""
    for t in thresholds:
        if value >= t['min']:
            return t['grade'], t['score']
    return thresholds[-1]['grade'], thresholds[-1]['score']
