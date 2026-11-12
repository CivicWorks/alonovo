"""Re-grade GHG emissions within GICS peer groups (core.sectors.peer_sector).

Uses the Scope 1 claims already in the DB, so nothing is fetched from NZDPU.
Same curve as import_ghg_data: A = lowest 20% of the sector ... F = highest 20%.

    python manage.py regrade_ghg --dry-run   # list grade changes only
    python manage.py regrade_ghg             # save them
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Claim, CompanyValueSnapshot
from core.sectors import peer_sector
from core.management.commands.import_ghg_data import Command as GhgImport


class Command(BaseCommand):
    help = "Re-grade GHG emissions within GICS peer groups using stored claims"

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        snaps = list(CompanyValueSnapshot.objects
                     .filter(value_id='ghg_emissions').select_related('company'))
        claims = {c.uri: c for c in Claim.objects.filter(
            uri__in=[u for s in snaps for u in (s.claim_uris or [])])}

        matches, skipped = [], []
        for s in snaps:
            claim = next((claims[u] for u in (s.claim_uris or []) if u in claims), None)
            if claim is None or claim.amt is None:
                skipped.append(s.company.name)
                continue
            matches.append({'company': s.company, 'snapshot': s,
                            's1_emissions': float(claim.amt), 'nzdpu_sector': ''})

        graded = GhgImport().compute_sector_grades(matches)

        changed = [m for m in graded if m['grade'] != m['snapshot'].grade]
        for m in sorted(changed, key=lambda m: (m['sector'], m['company'].name)):
            self.stdout.write(f"  {m['company'].name:40s} {m['snapshot'].grade} -> {m['grade']}"
                              f"   ({m['sector']}; was '{m['company'].sector}')")
        self.stdout.write(f"{len(graded)} graded, {len(changed)} change, "
                          f"{len(skipped)} skipped (no claim): {skipped}")

        if options['dry_run']:
            self.stdout.write("[DRY RUN] nothing saved")
            return
        with transaction.atomic():
            for m in changed:
                CompanyValueSnapshot.objects.filter(pk=m['snapshot'].pk).update(
                    grade=m['grade'], score=m['score'])
        self.stdout.write(self.style.SUCCESS(f"Saved {len(changed)} grade changes"))
