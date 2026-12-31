"""Import ICE contract awards from usaspending.gov, the federal government's spending records (public API, no key).

Read, check, then publish. For each company in RECIPIENTS it reads what U.S. Immigration and Customs Enforcement
awarded it since SINCE, checks what it read (check()), and only then writes, in one transaction per company:
- one ICE_AWARD claim per award: object = recipient as the government names it, statement = the award description
  in the government's own words, amt in USD, effective_date and end_date = period of performance,
  source_uri = the award's page on usaspending.gov
- one ICE_CONTRACT claim with the total obligated to it since SINCE, amt in USD
Claims are immutable: an award or total that changed gets a new claim, its URI ending in the time read, and readers
take the latest claim per award page. The ice_contracts snapshot is then set from the latest total with the
ice_contracts scoring rule (thresholds in millions). A company whose total since SINCE is not positive (nothing
awarded, or more returned than awarded) has no current ICE contracts: its ice_contracts snapshot is removed.
One company failing to read (network, API error) is reported and the others still run; the exit code is 1.

Whether a company runs detention or deportation (an F overall) is not decided here: that is an ice_detention claim
with its own source.

Run weekly, e.g. cron as deploy:
    0 5 * * 1  cd /opt/alonovo/backend && .venv/bin/python manage.py import_ice_awards
"""
import time
from datetime import date
from decimal import Decimal

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from core.barcode_providers import USER_AGENT
from core.models import Claim, Company, CompanyValueSnapshot, ScoringRule

API = 'https://api.usaspending.gov/api/v2/search/'
AWARD_PAGE = 'https://www.usaspending.gov/award/'
SINCE = '2024-10-01'
ICE = {'type': 'awarding', 'tier': 'subtier', 'name': 'U.S. Immigration and Customs Enforcement',
       'toptier_name': 'Department of Homeland Security'}
CONTRACTS = ['A', 'B', 'C', 'D']
AWARDS_SHOWN = 6           # largest awards linked from the ice_contracts finding
SECONDS_BETWEEN_REQUESTS = 1

# Company name in our database -> (text usaspending searches recipients for, how the recipient's name must start).
# The second part keeps out other recipients the search also finds, and takes in subsidiaries (B.I. Inc is GEO Group's).
RECIPIENTS = {
    'CoreCivic': ('CORECIVIC', ('CORECIVIC',)),
    'GEO Group': ('GEO GROUP', ('THE GEO GROUP', 'GEO ', 'B.I. INC')),
    'SOSi': ('SOS INTERNATIONAL', ('SOS INTERNATIONAL',)),
    'Government Support Services': ('GOVERNMENT SUPPORT SERVICES', ('GSS - GOVERNMENT',)),
    'Gravitas Investigations': ('GRAVITAS', ('GRAVITAS',)),
    'Palantir': ('PALANTIR', ('PALANTIR',)),
    'L3Harris': ('L3HARRIS', ('L3HARRIS',)),
    'Dell': ('DELL', ('DELL ',)),
    'Motorola Solutions': ('MOTOROLA', ('MOTOROLA',)),
    'Comcast': ('COMCAST', ('COMCAST',)),
    'Ecolab': ('ECOLAB', ('ECOLAB',)),
    'UPS': ('UNITED PARCEL SERVICE', ('UNITED PARCEL',)),
    'AT&T': ('AT&T', ('AT&T',)),
    'Accenture': ('ACCENTURE', ('ACCENTURE',)),
    'Amazon': ('AMAZON', ('AMAZON',)),
    'McKesson Corp.': ('MCKESSON', ('MCKESSON',)),
    'General Dynamics': ('GENERAL DYNAMICS', ('GENERAL DYNAMICS',)),
    'Henry Schein': ('HENRY SCHEIN', ('HENRY SCHEIN',)),
    'United Rentals, Inc.': ('UNITED RENTALS', ('UNITED RENTALS',)),
    'Agilent Technologies': ('AGILENT', ('AGILENT',)),
    'Marriott': ('MARRIOTT INTERNATIONAL', ('MARRIOTT',)),
    'Mettler Toledo': ('METTLER', ('METTLER',)),
}


def latest_awards(company):
    """Award page -> the latest ICE_AWARD claim for it."""
    latest = {}
    for c in Claim.objects.filter(subject=company.uri, claim_type='ICE_AWARD').order_by('created_at', 'id'):
        latest[c.source_uri] = c
    return latest


def latest_total(company):
    return (Claim.objects.filter(subject=company.uri, claim_type='ICE_CONTRACT', unit='USD', effective_date=SINCE)
            .order_by('-created_at', '-id').first())


class Command(BaseCommand):
    help = 'Import ICE contract awards from usaspending.gov into claims and set the ICE contracts grades'

    def add_arguments(self, parser):
        parser.add_argument('--company', help='Only this company (name as in RECIPIENTS)')
        parser.add_argument('--accept-drop', action='store_true',
                            help='Publish a total that fell by more than half since the last run (checked by hand first)')

    def handle(self, *args, company=None, accept_drop=False, **options):
        names = [company] if company else list(RECIPIENTS)
        unknown = [n for n in names if n not in RECIPIENTS]
        if unknown:
            raise CommandError(f'Not in RECIPIENTS: {unknown}')
        rule = ScoringRule.objects.filter(value_id='ice_contracts').order_by('-version').first()
        self.session = requests.Session()
        self.session.headers['User-Agent'] = USER_AGENT
        self.today = date.today()
        self.stamp = timezone.now().strftime('%Y-%m-%dT%H%M%S')
        failed = []
        for name in names:
            found = Company.objects.filter(name=name).first()
            if found is None:
                raise CommandError(f'No company named {name!r}')
            search, starts = RECIPIENTS[name]
            try:
                awards, total = self.read(search, starts)
            except (requests.RequestException, KeyError, ValueError) as e:
                self.stderr.write(self.style.ERROR(f'{name}: not read: {e}'))
                failed.append(name)
                continue
            problems = check(awards, total, latest_total(found), accept_drop)
            if problems:
                self.stderr.write(self.style.ERROR(f'{name}: not published: ' + '; '.join(problems)))
                failed.append(name)
                continue
            with transaction.atomic():
                self.save(found, awards, total, rule)
        if failed:
            raise CommandError(f'Not imported: {", ".join(failed)}')

    def post(self, path, body):
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        r = self.session.post(API + path, json=body, timeout=60)
        r.raise_for_status()
        return r.json()['results']

    def read(self, search, starts):
        filters = {'agencies': [ICE], 'time_period': [{'start_date': SINCE, 'end_date': self.today.isoformat()}],
                   'award_type_codes': CONTRACTS, 'recipient_search_text': [search]}
        mine = lambda who: (who or '').upper().startswith(starts)
        awards = self.post('spending_by_award/', {
            'filters': filters, 'limit': 50, 'sort': 'Award Amount', 'order': 'desc',
            'fields': ['Award ID', 'Recipient Name', 'Award Amount', 'Description', 'Start Date', 'End Date',
                       'generated_internal_id']})
        totals = self.post('spending_by_category/recipient/', {'filters': filters, 'limit': 50, 'page': 1})
        return ([a for a in awards if mine(a['Recipient Name'])],
                round(sum(t['amount'] for t in totals if mine(t['name']))))

    def claim(self, uri, **fields):
        return Claim.objects.create(uri=uri, date_observed=self.today, how_known='federal_spending_data',
                                    author='U.S. Immigration and Customs Enforcement, via usaspending.gov', **fields)

    def save(self, company, awards, total, rule):
        slug, new = slugify(company.name), 0
        latest = latest_awards(company)
        for a in awards:
            page = AWARD_PAGE + a['generated_internal_id']
            usd = Decimal(round(a['Award Amount'] or 0))
            fields = {'object': a['Recipient Name'], 'statement': a['Description'] or '', 'amt': usd,
                      'effective_date': a['Start Date'], 'end_date': a['End Date']}
            old = latest.get(page)
            if old and (old.object, old.statement, old.amt, iso(old.effective_date), iso(old.end_date)) == \
                    (fields['object'], fields['statement'], usd, fields['effective_date'], fields['end_date']):
                continue
            uri = 'urn:usaspending:award:' + a['generated_internal_id'] + (f':{self.stamp}' if old else '')
            latest[page] = self.claim(uri, subject=company.uri, claim_type='ICE_AWARD', unit='USD', source_uri=page, **fields)
            new += 1

        current = latest_total(company)
        if current is None or current.amt != total:
            uri = f'urn:usaspending:ice-total:{slug}:{SINCE}' + (f':{self.stamp}' if current else '')
            current = self.claim(
                uri, subject=company.uri, claim_type='ICE_CONTRACT', amt=Decimal(total), unit='USD',
                effective_date=SINCE, source_uri=API + 'spending_by_category/recipient/',
                statement=f'Obligated by ICE since {SINCE}, contracts to recipients named {", ".join(RECIPIENTS[company.name][1])}')
            new += 1

        shown = sorted(latest.values(), key=lambda c: c.amt, reverse=True)[:AWARDS_SHOWN]
        if total > 0:
            grade, score = rule.grade_for(total / 1e6)
            CompanyValueSnapshot.objects.update_or_create(company=company, value_id='ice_contracts', defaults={
                'score': score, 'grade': grade, 'claim_uris': [c.uri for c in shown] + [current.uri],
                'highlight_on_card': True, 'display_text': f'ICE contracts: ${total / 1e6:.2f}M since {SINCE[:7]}',
                'display_icon': 'warning', 'scoring_rule_version': rule.version})
            self.stdout.write(f'{company.name}: ${total:,} since {SINCE}, {len(awards)} awards, ICE contracts {grade}; {new} new claims')
        else:
            removed, _ = CompanyValueSnapshot.objects.filter(company=company, value_id='ice_contracts').delete()
            self.stdout.write(self.style.WARNING(
                f'{company.name}: total since {SINCE} is ${total:,}, no current ICE contracts'
                f'{"; ICE contracts finding removed" if removed else ""}; {new} new claims'))


def check(awards, total, previous, accept_drop):
    """What is wrong with an import before it is published; empty when it can be published."""
    problems = []
    if total > 0 and not awards:
        problems.append(f'total ${total:,} but no awards found')
    for a in awards:
        if not a.get('generated_internal_id'):
            problems.append(f"award {a.get('Award ID')} has no page on usaspending.gov")
        if not a.get('Start Date'):
            problems.append(f"award {a.get('Award ID')} has no start date")
    if previous is not None and previous.amt > 0 and total < previous.amt / 2 and not accept_drop:
        problems.append(f'total fell from ${previous.amt:,.0f} to ${total:,}; check by hand, then rerun with --accept-drop')
    return problems


def iso(d):
    return d.isoformat() if d else None
