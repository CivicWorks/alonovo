"""Import Guns Down America gun safety grades.

Grades from the Business Must Act scorecard, https://www.businessmustact.org/. The grades and the
company page each one comes from are in data/checked_scores.jsonl.
"""
from django.core.management.base import BaseCommand
from core.checked_scores import import_checked
from core.models import ScoringRule, Value


class Command(BaseCommand):
    help = "Import Guns Down America business scorecard data"

    def handle(self, *args, **options):
        self.create_value()
        self.create_scoring_rule()
        count = import_checked('gun_safety', self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"Done! {count} companies"))

    def create_value(self):
        Value.objects.update_or_create(
            slug='gun_safety',
            defaults={
                'name': 'Gun Safety Policies',
                'description': 'Guns Down America scorecard rating company gun policies, sales practices, and advocacy',
                'value_type': 'categorical_grade',
                'is_fixed': False,
                'is_disqualifying': False,
                'card_display_template': 'Gun safety: {label}',
                'card_icon': 'shield',
            }
        )

    def create_scoring_rule(self):
        ScoringRule.objects.update_or_create(
            value_id='gun_safety',
            version=1,
            defaults={
                'effective_date': '2026-01-01',
                'config': {
                    'type': 'categorical',
                    'note': 'Guns Down America letter grades based on gun policies',
                    'mapping': {
                        'A': {'grade': 'A', 'score': 1.0},
                        'B': {'grade': 'B', 'score': 0.5},
                        'C': {'grade': 'C', 'score': 0.0},
                        'D': {'grade': 'D', 'score': -0.5},
                        'F': {'grade': 'F', 'score': -1.0},
                    }
                }
            }
        )
