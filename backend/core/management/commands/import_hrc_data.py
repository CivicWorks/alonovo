"""Import HRC Corporate Equality Index (CEI) ratings for LGBTQ+ workplace equality.

Ratings 0-100 from HRC's employer ratings appendix and company pages. The numbers and the document
each one comes from are in data/checked_scores.jsonl.
"""
from django.core.management.base import BaseCommand
from core.checked_scores import import_checked
from core.models import ScoringRule, Value


class Command(BaseCommand):
    help = "Import HRC Corporate Equality Index (LGBTQ+ workplace equality) data"

    def handle(self, *args, **options):
        self.create_value()
        self.create_scoring_rule()
        count = import_checked('lgbtq_equality', self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"Done! {count} companies"))

    def create_value(self):
        Value.objects.update_or_create(
            slug='lgbtq_equality',
            defaults={
                'name': 'LGBTQ+ Workplace Equality',
                'description': 'HRC Corporate Equality Index score measuring LGBTQ+ inclusive workplace policies, benefits, and practices (0-100)',
                'value_type': 'metric',
                'is_fixed': False,
                'is_disqualifying': False,
                'card_display_template': 'CEI: {amt}/100',
                'card_icon': 'rainbow',
            }
        )

    def create_scoring_rule(self):
        ScoringRule.objects.update_or_create(
            value_id='lgbtq_equality',
            version=1,
            defaults={
                'effective_date': '2026-01-01',
                'config': {
                    'type': 'threshold',
                    'note': 'HRC CEI 0-100 scale. 100 = best practices employer.',
                    'thresholds': [
                        {'min': 90, 'grade': 'A', 'score': 1.0},
                        {'min': 75, 'grade': 'B', 'score': 0.6},
                        {'min': 50, 'grade': 'C', 'score': 0.0},
                        {'min': 25, 'grade': 'D', 'score': -0.5},
                        {'min': 0, 'grade': 'F', 'score': -1.0},
                    ]
                }
            }
        )
