"""Scores read from data/checked_scores.jsonl.

One line per company and value. Each number was read in the publisher's own document, and the line
names that document (source_uri), its year (period) and the words or table row (statement).
A company the publisher does not rate has no line, so it gets no claim, grade or badge.
To add or correct a number, change the file; never type a number into a command.
"""
import json
from decimal import Decimal
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from .models import Claim, Company, CompanyBadge, CompanyValueSnapshot, ScoringRule

DATA_PATH = Path(__file__).resolve().parents[2] / 'data' / 'checked_scores.jsonl'
MINUS_STEP = 0.15


def dollars(amount):
    if amount >= 1000000:
        return f"${amount / 1000000:.1f}M"
    if amount >= 1000:
        return f"${amount / 1000:.0f}K"
    return f"${amount:,.0f}"


def tax_text(row):
    versus = 'net rebate' if row['amt'] < 0 else 'vs. 21% statutory'
    return f"Tax rate: {row['amt']:.1f}% ({row['period']}, {versus})"


def cei_text(row):
    unofficial = ', unofficial' if row.get('unofficial') else ''
    return f"CEI: {row['amt']}/100 ({row['period']}{unofficial})"


VALUES = {
    'forced_labor': {
        'claim_type': 'FORCED_LABOR_SCORE', 'unit': 'ktc_benchmark_score', 'how_known': 'official_benchmark',
        'priority': 2, 'icon': 'users',
        'text': lambda row: f"Supply chain labor: {row['amt']}/100 ({row['period']})",
    },
    'gun_safety': {
        'claim_type': 'GUN_SAFETY_GRADE', 'unit': '', 'how_known': 'advocacy_scorecard',
        'priority': 1, 'icon': 'shield',
        'text': lambda row: f"Gun safety: {row['label']} ({row['period']})",
    },
    'lgbtq_equality': {
        'claim_type': 'LGBTQ_EQUALITY_SCORE', 'unit': 'hrc_cei_score', 'how_known': 'official_report',
        'priority': 2, 'icon': 'rainbow', 'text': cei_text,
    },
    'tax_fairness': {
        'claim_type': 'EFFECTIVE_TAX_RATE', 'unit': 'percent', 'how_known': 'public_analysis',
        'priority': 2, 'icon': 'landmark', 'text': tax_text,
    },
    'corporate_lobbying': {
        'claim_type': 'LOBBYING_SPEND', 'unit': 'USD', 'how_known': 'WEB_DOCUMENT',
        'priority': 3, 'icon': 'megaphone',
        'text': lambda row: f"Lobbying: {dollars(row['amt'])} ({row['period']})",
    },
}


def load_rows(value_slug):
    with open(DATA_PATH, encoding='utf-8') as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [row for row in rows if row['value'] == value_slug]


def grade_row(rule, row):
    """Grade and score for one row under the value's scoring rule."""
    if 'thresholds' in rule.config:
        for t in rule.config['thresholds']:
            if row['amt'] >= t['min']:
                return t['grade'], t['score']
        raise ValueError(f"{row['claim_uri']}: {row['amt']} is below every threshold")
    # Letter grades: the publisher's own letter is shown. The rule lists no minus grades; a minus
    # scores 0.15 under its letter, as A- (0.85) does in the farm_animal_welfare rule.
    label = row['label']
    mapping = rule.config['mapping']
    if label in mapping:
        return label, mapping[label]['score']
    if label.endswith('-'):
        return label, round(mapping[label[0]]['score'] - MINUS_STEP, 2)
    raise ValueError(f"{row['claim_uri']}: no score for grade {label}")


def get_company(row):
    company = Company.objects.filter(uri=row['company_uri']).first()
    if company is None and row['ticker']:
        company = Company.objects.filter(ticker=row['ticker']).first()
    if company is None:
        company = Company.objects.create(
            uri=row['company_uri'], ticker=row['ticker'], name=row['name'], sector=row['sector'])
    return company


def get_claim(row, company, spec):
    amt = Decimal(str(row['amt'])) if 'amt' in row else None
    claim = Claim.objects.filter(uri=row['claim_uri']).first()
    if claim is None:
        return Claim.objects.create(
            uri=row['claim_uri'], subject=company.uri, claim_type=spec['claim_type'],
            amt=amt, unit=spec['unit'], label=row.get('label', ''),
            effective_date=row['effective_date'], date_observed=row['checked'],
            source_uri=row['source_uri'], how_known=spec['how_known'],
            author=row['publisher'], statement=row['statement'])
    if (claim.amt, claim.label) != (amt, row.get('label', '')):
        raise ValueError(f"{claim.uri} already holds another number; a corrected number needs a new claim_uri")
    return claim


@transaction.atomic
def import_checked(value_slug, log=lambda line: None):
    """Write claims, snapshots and badges for one value. Returns how many companies it covers."""
    spec = VALUES[value_slug]
    rule = ScoringRule.objects.filter(value_id=value_slug).order_by('-version').first()
    rows = load_rows(value_slug)
    for row in rows:
        company = get_company(row)
        claim = get_claim(row, company, spec)
        grade, score = grade_row(rule, row)
        text = spec['text'](row)
        CompanyValueSnapshot.objects.update_or_create(
            company=company, value_id=value_slug,
            defaults={
                'score': score, 'grade': grade, 'claim_uris': [claim.uri],
                'highlight_on_card': True, 'highlight_priority': spec['priority'],
                'display_text': text, 'display_icon': spec['icon'],
                'scoring_rule_version': rule.version, 'computed_at': timezone.now(),
            })
        CompanyBadge.objects.update_or_create(
            company=company, value_id=value_slug,
            defaults={
                'label': text,
                'badge_type': 'positive' if score > 0.3 else ('negative' if score < -0.3 else 'neutral'),
                'source_claim_uri': claim.uri, 'priority': spec['priority'],
            })
        log(f"  {company.name}: {text} = {grade}")
    return len(rows)
