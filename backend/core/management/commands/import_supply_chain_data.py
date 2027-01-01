"""Import KnowTheChain forced labor / supply chain benchmark scores.

Scores 0-100 from KnowTheChain's benchmark reports (food and beverage 2023, ICT 2022, apparel and
footwear 2023). The numbers and the report each one comes from are in data/checked_scores.jsonl.
"""
from django.core.management.base import BaseCommand
from core.checked_scores import import_checked
from core.models import ScoringRule, Value


class Command(BaseCommand):
    help = "Import KnowTheChain supply chain / forced labor benchmark data"

    def handle(self, *args, **options):
        self.create_value()
        self.create_scoring_rule()
        count = import_checked('forced_labor', self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"Done! {count} companies"))

    def create_value(self):
        Value.objects.update_or_create(
            slug='forced_labor',
            defaults={
                'name': 'Supply Chain Labor Rights',
                'description': 'KnowTheChain benchmark measuring company efforts to address forced labor risks in supply chains (0-100)',
                'value_type': 'metric',
                'is_fixed': False,
                'is_disqualifying': False,
                'card_display_template': 'Labor: {amt}/100',
                'card_icon': 'users',
            }
        )

    def create_scoring_rule(self):
        ScoringRule.objects.update_or_create(
            value_id='forced_labor',
            version=1,
            defaults={
                'effective_date': '2026-01-01',
                'config': {
                    'type': 'threshold',
                    'note': 'KnowTheChain 0-100 scale. Most companies score below 50. Average is ~25.',
                    'thresholds': [
                        {'min': 60, 'grade': 'A', 'score': 1.0},
                        {'min': 40, 'grade': 'B', 'score': 0.5},
                        {'min': 25, 'grade': 'C', 'score': 0.0},
                        {'min': 10, 'grade': 'D', 'score': -0.5},
                        {'min': 0, 'grade': 'F', 'score': -1.0},
                    ]
                }
            }
        )
