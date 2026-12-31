import json
from pathlib import Path
from django.core.management.base import BaseCommand
from core.models import Company


class Command(BaseCommand):
    help = 'Load the first companies from scored_companies.json (lobbying numbers: import_initial_data)'

    def handle(self, *args, **options):
        data_path = Path(__file__).resolve().parent.parent.parent.parent.parent / 'data' / 'scored_companies.json'

        with open(data_path) as f:
            data = json.load(f)

        for company_data in data['companies']:
            ticker = company_data['ticker']
            Company.objects.update_or_create(
                ticker=ticker,
                defaults={
                    'uri': f"urn:alonovo:company:{ticker.lower()}",
                    'name': company_data['name'],
                    'sector': company_data['sector'],
                }
            )

        self.stdout.write(self.style.SUCCESS(f"Loaded {len(data['companies'])} companies"))
