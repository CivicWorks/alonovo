# One source of truth (Taiga story 51), 2026-12-31

For anyone working on Alonovo or shoppingforabetter.world next. What changed, why, and the patterns to keep.
Story: https://marten.linkedtrust.us/p/alonovo/board?story=51

## Principles

1. **One set of data, one grade.** The database is the only copy. `backend/core/grading.py` is the only place an
   overall grade is worked out; alonovo.cooperation.org, shoppingforabetter.world and `/api/scan/` only show it.
2. **Real data from the publisher, on a schedule.** Imports read the source's own feed or API, never a file someone
   copied once. Each import reads, checks, then publishes (`import_ice_awards.py` is the model).
3. **Provenance on every fact.** One fact per claim, each field in its own column, `source_uri` is the exact page,
   `statement` in the source's words, dates for when it holds. No JSON blobs for facts.
4. **Claims are never edited or deleted.** A changed fact is a new claim; readers take the latest.
5. **Everything that runs is in git.** Code, nginx sites (`deploy/nginx/`), cron jobs (`deploy/crontab`).
6. **Do not break the live sites.** Back up before data writes, check before publishing, reload gracefully, test both
   sites after.

## What changed

| Change | Where | Why |
|---|---|---|
| Overall grades moved into the backend | `backend/core/grading.py` (from alonovo-shop `design/build.py`) | Each site had its own grade code and the grades differed |
| `overall_grade`, `overall_grade_plain`, `category`, `category_peers` on companies | `backend/core/serializers.py` | Sites show the backend grade, curve on (default) or off |
| Scanner grade = site grade | `serializers.OverallGradeFields`, shared by the web and mobile serializers | `/api/scan/` had a third, simpler formula |
| Scanner alternatives ranked by grade in the same category | `views_mobile._get_alternatives` | It ranked by a flat average and suggested worse-graded companies |
| `/api/shop/` | `backend/core/views_shop.py` | The shop read a `data.json` copy; now it reads the database |
| `Company.category` | migration 0012, admin | The curve is inside a category (Costco against Walmart) |
| `Claim.end_date` | migration 0013, admin | A contract's period of performance end has its own column |
| `ScoringRule.grade_for()` | `backend/core/models.py` | The same threshold function was copied into 7 commands |
| ICE contracts imported weekly from usaspending.gov | `import_ice_awards`, `deploy/crontab` | Was a one-time file; now live, checked before publishing. A company with no positive total since 2024-10-01 has no ICE contracts finding (Ecolab, UPS) |
| ICE contracts rule v2 | `ScoringRule` | v1 gave an A to any total under $1,000 |
| Automatic F only for `ice_detention` | `Value.is_disqualifying`; `ice_collaborator` and `tobacco_products` no longer | Owner's rules: detention, deportation flights or tracking people for ICE is an F; nothing else is automatic |
| `ice_detention` claims for SOSi, Government Support Services, Gravitas (skip tracing), Palantir (case management), Avelo (deportation flights) | claims `urn:alonovo:2026-12-31:*:ice-detention`, scoring rule v2 | Each automatic F now has its own claim with the exact award page or news story |
| Target and Avelo news quotes | `ICE_NEWS` claims | Quoted word for word with link, as the shop shows them |
| Low-Wage 100 inside Worker Rights | `Value.display_group` | Owner's rule |
| Shop served from a git checkout | `/opt/alonovo-shop`, nginx `shoppingforabetter.world` | Copies of files outside git are gone |
| Shop repo: data copies and grade code removed | alonovo-shop commit "Live site reads the Alonovo API only" | `data.json`, `build.py`, `ice*.json`, `ice.py`, `bestsellers.jsonl` |
| Frontend shows the backend grade | `frontend/src/lib/utils.ts` | Except for logged-in users with personal weights (open item) |
| Methodology text | `frontend/src/routes/list/+page.svelte` | Describes the category curve |

Removed after they were used once: `load_shop_data` (loaded the shop's files) and `data/ice/`. The 100 claims it
created were deleted the same day and replaced by the live import (backup: `backups_manual/alonovo_pgdump_20261231_062820_before_cleanup.sql`).

## Checked on 2026-12-31

- All 471 graded companies: the same grade from `/api/companies/`, `/api/shop/`, the scanner and the Alonovo frontend code.
- Curve on: Costco A, Altria D+; CoreCivic, GEO, Palantir, Avelo F. Curve off: Costco B-.
- Before/after list of every changed letter: 245 of 471 changed from the old site (global curve, 3 issues).
- Shop works at phone width (390 px), no horizontal scroll, no script errors.

## Open

- Push both repos to GitHub: this VM has no working GitHub key.
- `www.shoppingforabetter.world` has no DNS record.
- Restart `alonovo-backend` once so it reads `shoppingforabetter.world` in `ALLOWED_HOSTS`, then change the shop
  nginx site to `proxy_set_header Host $host;` (and its copy in `deploy/nginx/`).
- `refresh_deals` runs daily but `BESTBUY_API_KEY` is not set, so deals are not refreshed; the only deals are 153
  Cause Cart items read 2026-11-24, so the shop shows no prices (a price shows only if read within a day).
  `crawl_cause_cart`/`load_cause_cart` are not scheduled.
- Products (459) are from seed lists (`top_grocery_products_2026`, `blackfriday_2026`), not a live feed.
- Personal weights on Alonovo still change the letter in the browser; the shop's "cares" only change the order.
- No curve on/off switch on Alonovo yet (the story asks that it is always clear which is shown).
- Claims that break the provenance rules (ESG graded on the wrong scale, home-page sources, missing statements): ticket 006.
- Green America, B Lab, PETA, best sellers: ticket 005. The shop hides Green America (`NOT_ALLOWED` in `views_shop.py`); Alonovo still shows it.
- No way for customers to reach us on the shop ("Get involved" has no link).
- No CI/CD yet: deploys are by hand on the VM.
