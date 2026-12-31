"""Import human rights scores from the World Benchmarking Alliance (worldbenchmarkingalliance.org), for our companies.

Read, check, then publish. Lists WBA's company pages from its sitemap (about 2,000), matches them to our companies
by name (core.names: exact matches only; near matches are listed to check by hand), reads each matched company's
page and takes its scores:
- Corporate Human Rights Benchmark (value wba_chrb)
- Social Benchmark (value wba_social): respect for human rights, decent work, ethical conduct
One claim per company, benchmark and score (source_uri = the company's WBA page); a changed score is a new claim.
Each value's snapshot comes from the latest claim under its latest ScoringRule. Both values are in the Human rights
area.

Checks: the page's name matches the company; a score is between 0 and 100.
Terms: "Our work is licensed under the Creative Commons Attribution 4.0 International License"
(https://www.worldbenchmarkingalliance.org/disclaimer): credit WBA and link the page (the claim's source_uri).
Run weekly (deploy/crontab). usage: manage.py import_wba_benchmarks [--company NAME]
"""
import html
import re
import time
from datetime import date

import requests
from django.core.management.base import BaseCommand
from django.db import transaction

from core.barcode_providers import USER_AGENT
from core.models import Claim, Company, CompanyValueSnapshot, ScoringRule, Value
from core.names import match_companies, name_key

SITE = 'https://www.worldbenchmarkingalliance.org'
SITEMAP = SITE + '/sitemap.xml'
SECONDS_BETWEEN_REQUESTS = 1
BENCHMARKS = {   # name on the page -> value
    'Corporate Human Rights Benchmark': 'wba_chrb',
    'Social Benchmark': 'wba_social',
}
VALUES = {
    'wba_chrb': ('Corporate Human Rights Benchmark', 'World Benchmarking Alliance score for how a company respects human '
                 'rights in its own operations and supply chain, 0 to 100.'),
    'wba_social': ('Social Benchmark', 'World Benchmarking Alliance score for respect for human rights, decent work and '
                   'ethical conduct, 0 to 100.'),
}
# WBA scores run low (most companies are under 40); a higher score is better
THRESHOLDS = [{'min': 60, 'grade': 'A', 'score': 1.0}, {'min': 45, 'grade': 'B', 'score': 0.5},
              {'min': 30, 'grade': 'C', 'score': 0.0}, {'min': 15, 'grade': 'D', 'score': -0.5},
              {'min': 0, 'grade': 'F', 'score': -1.0}]


def setup_values():
    for slug, (name, description) in VALUES.items():
        value, _ = Value.objects.get_or_create(slug=slug, defaults={
            'name': name, 'description': description, 'value_type': 'metric', 'display_group': 'Human Rights Benchmarks',
            'area': 'Human rights', 'card_icon': 'shield'})
        ScoringRule.objects.get_or_create(value=value, version=1, defaults={
            'config': {'type': 'threshold', 'thresholds': THRESHOLDS}, 'effective_date': date(2026, 12, 31)})


class Command(BaseCommand):
    help = 'Import human rights benchmark scores from the World Benchmarking Alliance'

    def add_arguments(self, parser):
        parser.add_argument('--company', help='Only this company (our name)')

    def handle(self, *args, company=None, **options):
        setup_values()
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        self.today = date.today()
        pages = {u.rstrip('/').rsplit('/', 1)[-1]: u for u in re.findall(r'<loc>([^<]*/company/[^<]+)</loc>', self.get(SITEMAP))}
        companies = Company.objects.filter(**({'name': company} if company else {}))
        matches, to_check = match_companies(pages, companies)
        published = 0
        for slug, ours in sorted(matches.items()):
            raw = self.get(pages[slug])
            name, scores = read_page(raw)
            problems = check(ours, name, scores)
            if problems:
                self.stderr.write(self.style.ERROR(f'{ours.name}: not published: ' + '; '.join(problems)))
                continue
            with transaction.atomic():
                self.save(ours, pages[slug], scores)
            published += 1
        self.stdout.write(f'WBA: {published} companies published of {len(matches)} matched')
        if to_check:
            self.stdout.write('Check by hand (ours -> WBA page): ' + ', '.join(f'{a} -> {b}' for a, b in to_check))

    def get(self, url):
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        r = self.session.get(url, timeout=60)
        r.raise_for_status()
        return r.text

    def save(self, company, url, scores):
        for bench, amt in scores.items():
            slug = BENCHMARKS[bench]
            uri = f'urn:wba:{url.rstrip("/").rsplit("/", 1)[-1]}:{slug}:{amt}'
            claim = Claim.objects.filter(uri=uri).first() or Claim.objects.create(
                uri=uri, subject=company.uri, claim_type='WBA_BENCHMARK_SCORE', label=slug, amt=amt, unit='score_0_100',
                statement=f'{bench}: {amt}/100', effective_date=self.today, source_uri=url, how_known='published_benchmark',
                date_observed=self.today, author='World Benchmarking Alliance (CC BY 4.0)')
            rule = ScoringRule.objects.filter(value_id=slug).order_by('-version').first()
            grade, score = rule.grade_for(float(amt))
            CompanyValueSnapshot.objects.update_or_create(company=company, value_id=slug, defaults={
                'score': score, 'grade': grade, 'claim_uris': [claim.uri], 'display_text': f'{bench}: {amt:g}/100',
                'display_icon': 'shield', 'scoring_rule_version': rule.version})
        self.stdout.write(f'{company.name}: ' + ', '.join(f'{b} {a:g}' for b, a in scores.items()))


def read_page(raw):
    title = re.search(r'<h1[^>]*>(.*?)</h1>', raw, re.S)
    name = ' '.join(re.sub(r'<[^>]+>', ' ', html.unescape(title.group(1))).split()) if title else ''
    text = ' '.join(re.sub(r'<[^>]+>', ' ', html.unescape(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', raw, flags=re.S))).split())
    scores = {}
    for bench in BENCHMARKS:
        m = re.search(re.escape(bench) + r' (\d+(?:\.\d+)?)/100', text)
        if m:
            scores[bench] = float(m.group(1))
    return name, scores


def check(company, name, scores):
    problems = []
    if name_key(name) != name_key(company.name) and not name_key(name).startswith(name_key(company.name)):
        problems.append(f'page is for {name!r}')
    problems += [f'{b} score {a} is not 0-100' for b, a in scores.items() if not 0 <= a <= 100]
    if not scores:
        problems.append('no human rights benchmark score on the page')
    return problems
