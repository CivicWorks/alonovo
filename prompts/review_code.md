# Review: code

Read `CLAUDE.md` and `docs/story-51-one-source-of-truth.md` first. Review the backend (`backend/core/`) and
frontend (`frontend/src/`) for:

1. Correctness: wrong results, crashes, edge cases (no snapshots, no category, empty API responses).
2. One source of truth: any place other than `backend/core/grading.py` that works out an overall grade.
3. DRY: the same logic in two places (search `management/commands/` especially).
4. Patterns: imports read, check, then publish in a transaction (model: `import_ice_awards.py`); no JSON blobs for
   facts; nothing hard-coded that belongs in the database.
5. Scale: queries inside loops, endpoints that load whole tables per request without caching.

Report each finding with file:line, what goes wrong and a concrete case. Do not change code; list findings,
most serious first. Run `cd backend && .venv/bin/python manage.py check` and `cd frontend && npm run check`
(9 errors in `+page.svelte` files existed before 2026-12-31).
