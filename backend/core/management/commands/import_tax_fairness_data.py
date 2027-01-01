"""Import effective federal corporate income tax rates, 2018-2022.

Rates from ITEP, "Corporate Tax Avoidance in the First Five Years of the Trump Tax Law" and its
table of companies. The numbers and the document each one comes from are in data/checked_scores.jsonl.
"""
from django.core.management.base import BaseCommand
from core.checked_scores import import_checked
from core.models import ScoringRule, Value


class Command(BaseCommand):
    help = "Import ITEP corporate tax fairness data"

    def handle(self, *args, **options):
        self.create_value()
        self.create_scoring_rule()
        count = import_checked('tax_fairness', self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"Done! {count} companies"))

    def create_value(self):
        Value.objects.update_or_create(
            slug='tax_fairness',
            defaults={
                'name': 'Corporate Tax Fairness',
                'description': 'Effective corporate tax rate vs. 21% statutory rate. Based on ITEP analysis of SEC filings.',
                'value_type': 'metric',
                'is_fixed': False,
                'is_disqualifying': False,
                'card_display_template': 'Eff. tax: {amt}%',
                'card_icon': 'landmark',
            }
        )

    def create_scoring_rule(self):
        ScoringRule.objects.update_or_create(
            value_id='tax_fairness',
            version=1,
            defaults={
                'effective_date': '2026-01-01',
                'config': {
                    'type': 'threshold',
                    'note': 'Effective tax rate. US statutory rate is 21%. Higher = paying fair share.',
                    'thresholds': [
                        {'min': 18, 'grade': 'A', 'score': 1.0},
                        {'min': 12, 'grade': 'B', 'score': 0.5},
                        {'min': 5, 'grade': 'C', 'score': 0.0},
                        {'min': 0, 'grade': 'D', 'score': -0.5},
                        {'min': -100, 'grade': 'F', 'score': -1.0},
                    ]
                }
            }
        )
