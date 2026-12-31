# Review: data accuracy and provenance

Read `CLAUDE.md` ("Adding New Data") and ticket `tickets/005-remove-data-we-may-not-use.md`. Read-only: query
with `cd /opt/alonovo/backend && sudo -u deploy .venv/bin/python manage.py shell`. Never edit or delete claims.

Check and count, per `claim_type` and per source:
1. `source_uri` is the exact page with the fact, not a home page (path `/` or empty).
2. `statement` says what was found; `effective_date` is set.
3. Every `CompanyValueSnapshot.claim_uris` entry exists as a claim, and the snapshot's grade follows from its
   claims under the value's latest `ScoringRule`.
4. Sources we may not use (ticket 005) and where they are still shown or counted.
5. Spot-check 10 random claims against their `source_uri`: does the page say what the claim says?
6. Companies with an overall grade but no `Company.category`.

Report counts, examples (claim URIs) and what to fix, most serious first.
