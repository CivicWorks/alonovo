"""Import animal-testing status from PETA's Beauty Without Bunnies list (crueltyfree.peta.org), for our companies.

Read, check, then publish. Reads PETA's list of all companies (WordPress API, about 7,000), matches them to our
companies by name, and reads each matched company's own page:
- status from the page (its CSS class): does not test -> cruelty_free, working for regulatory change ->
  working_toward, tests -> tests_on_animals
- vegan, separately: the page's "All products are vegan" mark
- PETA's own words from the page, and the page's last-modified date
One CRUELTY_FREE_STATUS claim per company and page version (source_uri = the company's PETA page), one
VEGAN_STATUS claim when PETA marks all products vegan, then the cruelty_free snapshot from the latest
ScoringRule. Vegan is recorded, not graded: a vegan company is cruelty-free, and that is what is graded.

Checks before publishing: the page has a known status; a PETA name that matches two of our companies, or two PETA
pages that match one company, is skipped and reported; a status that changed since this importer last read the
page is reported, and published only with --accept-changes.

Terms: PETA publishes no data-reuse terms for this list (checked 2026-12-31; robots.txt allows it). Ticket 005.
Run weekly (deploy/crontab). usage: manage.py import_peta_cruelty_free [--company NAME] [--accept-changes]
"""
import html
import re
import time
from datetime import date

import requests
from django.core.management.base import BaseCommand
from django.db import transaction

from core.barcode_providers import USER_AGENT
from core.models import Claim, Company, CompanyValueSnapshot, ScoringRule

SITE = 'https://crueltyfree.peta.org'
LIST_API = SITE + '/wp-json/wp/v2/company'
STATUS = {'does-not-test': 'cruelty_free', 'working-for-regulatory-change': 'working_toward', 'does-test': 'tests_on_animals'}
NO_STATUS = {'unknown'}   # PETA lists the company without a status: no claim
TEXT = {'cruelty_free': 'Cruelty-free', 'working_toward': 'Working toward cruelty-free', 'tests_on_animals': 'Tests on animals'}
SECONDS_BETWEEN_REQUESTS = 1
SUFFIXES = re.compile(r'\b(the|co|company|companies|inc|incorporated|corp|corporation|llc|ltd|limited|plc|group|holdings|sa|ag|nv)\b')


def key(name):
    """Name for matching: no parenthetical owner, no company suffixes, letters and digits only."""
    name = html.unescape(name).lower().replace('’', "'")
    name = re.sub(r'\(.*?\)', ' ', name).replace('&', ' and ')
    return re.sub(r'[^a-z0-9]', '', SUFFIXES.sub(' ', name))


def page_text(raw):
    t = html.unescape(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', raw, flags=re.S))
    return ' '.join(re.sub(r'<[^>]+>', ' ', t).split())


class Command(BaseCommand):
    help = "Import animal-testing status from PETA's list for our companies"

    def add_arguments(self, parser):
        parser.add_argument('--company', help='Only this company (our name)')
        parser.add_argument('--accept-changes', action='store_true', help='Publish statuses that changed since the last read (checked by hand first)')

    def handle(self, *args, company=None, accept_changes=False, **options):
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        self.today = date.today()
        rule = ScoringRule.objects.filter(value_id='cruelty_free').order_by('-version').first()
        ours = {}
        for c in Company.objects.filter(**({'name': company} if company else {})):
            ours.setdefault(key(c.name), []).append(c)
        pages = {}
        for p in self.read_list():
            k = key(p['title']['rendered'])
            if k in ours:
                pages.setdefault(k, []).append(p)
        published = skipped = unknown = 0
        for k, found in sorted(pages.items()):
            companies = ours[k]
            if len(companies) > 1 or len(found) > 1:
                self.stderr.write(self.style.WARNING(f'{k}: skipped, {len(companies)} of our companies and {len(found)} PETA pages match'))
                skipped += 1
                continue
            company, p = companies[0], found[0]
            status, vegan, statement = self.read_page(p['link'])
            if status == 'unknown':
                unknown += 1
                continue
            problems = check(company, p['link'], status, accept_changes)
            if problems:
                self.stderr.write(self.style.ERROR(f'{company.name}: not published: ' + '; '.join(problems)))
                skipped += 1
                continue
            with transaction.atomic():
                self.save(company, p, status, vegan, statement, rule)
            published += 1
        self.stdout.write(f'PETA: {published} companies published, {unknown} without a PETA status, {skipped} skipped, {len(ours)} of ours looked for')

    def get(self, url, **params):
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        r = self.session.get(url, params=params, timeout=60)
        r.raise_for_status()
        return r

    def read_list(self):
        page, pages = 1, 1
        while page <= pages:
            r = self.get(LIST_API, per_page=100, page=page, _fields='id,link,title,modified')
            pages = int(r.headers.get('X-WP-TotalPages', 1))
            yield from r.json()
            page += 1

    def read_page(self, url):
        raw = self.get(url).text
        found = re.search(r'single-company--([a-z-]+)', raw)
        status = (STATUS.get(found.group(1)) or ('unknown' if found.group(1) in NO_STATUS else None)) if found else None
        vegan = 'title="All products are vegan"' in raw
        text = page_text(raw)
        start = text.find(' Company Website ')
        end = min([i for i in (text.find('Search for more'), text.find('Where to Find')) if i > 0] or [len(text)])
        statement = text[start + len(' Company Website '):end].strip() if start > 0 else ''
        return status, vegan, statement[:500]

    def save(self, company, p, status, vegan, statement, rule):
        modified = p['modified'][:10]
        slug = p['link'].rstrip('/').rsplit('/', 1)[-1]
        uri = f'urn:peta:{slug}:{modified}'
        claim = Claim.objects.filter(uri=uri).first() or Claim.objects.create(
            uri=uri, subject=company.uri, claim_type='CRUELTY_FREE_STATUS', label=status, statement=statement,
            effective_date=modified, source_uri=p['link'], how_known='published_list', date_observed=self.today,
            author="PETA, Beauty Without Bunnies")
        if vegan and not Claim.objects.filter(uri=uri + ':vegan').exists():
            Claim.objects.create(uri=uri + ':vegan', subject=company.uri, claim_type='VEGAN_STATUS', label='all_products_vegan',
                                 statement='All products are vegan', effective_date=modified, source_uri=p['link'],
                                 how_known='published_list', date_observed=self.today, author="PETA, Beauty Without Bunnies")
        m = rule.config['mapping'][status]
        CompanyValueSnapshot.objects.update_or_create(company=company, value_id='cruelty_free', defaults={
            'score': m['score'], 'grade': m['grade'], 'claim_uris': [claim.uri], 'display_text': TEXT[status],
            'display_icon': 'rabbit', 'scoring_rule_version': rule.version})
        self.stdout.write(f'{company.name}: {TEXT[status]}{" (all products vegan)" if vegan else ""}, PETA page {modified}')


def check(company, link, status, accept_changes):
    """What is wrong before publishing; empty when it can be published."""
    if status is None:
        return [f'no known status on {link}']
    last = (Claim.objects.filter(subject=company.uri, claim_type='CRUELTY_FREE_STATUS', how_known='published_list')
            .order_by('-effective_date', '-created_at').first())
    if last and last.label != status and not accept_changes:
        return [f'status changed from {last.label} to {status}; check {link}, then rerun with --accept-changes']
    return []
