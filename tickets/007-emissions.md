# 007: What to do with emissions

On 2026-12-31 the `ghg_emissions` value was unpublished (`Value.is_published = False`): its findings are not shown
or counted on either site or the scanner. Its claims and snapshots are kept. Owner: "pull emissions from the grade
for now", "it's like a total value which just makes big companies look bad".

## Why it was pulled

- **Absolute tons.** Grades were by total Scope 1 tons, ranked within a sector (A = lowest 20%). Size, not
  performance, decided the grade: Apple 55,200 t and Microsoft 139,413 t were F.
- **Wrong matches.** Some companies carry another entity's record: Intel 10.48 t (2022), Samsung 4,539 t (2022),
  far below either company's own operations.
- **Dead links.** Claim links `https://nzdpu.com/external/by-nzid?nz_id=...` 404; NZDPU moved to
  climatedatautility.org (per-company pages `https://climatedatautility.org/companies/{id}`).
- **Permission.** Climate Data Utility terms forbid automated access and cap CDP data at 50 companies per session
  for non-commercial use (https://climatedatautility.org/terms-of-service). The monthly `alonovo-ghg-import`
  timer still runs `import_ghg_data` against it.

## Options found (source research, 2026-12-31)

| Source | What | Access | Terms |
|---|---|---|---|
| SBTi Target Dashboard | target status per company (validated, 1.5°C, net-zero year), 16,336 rows, weekly | `files.sciencebasedtargets.org/production/files/companies-excel.xlsx` | non-commercial with credit and link |
| Climate Data Utility | Scope 1/2/3 by company from CDP and others | API works | forbids automated access |
| EPA GHGRP | US facility emissions by parent company, latest 2023 | API, public | US government; Colgate-Palmolive not in it |

## To decide

- What to grade: targets (SBTi), intensity (emissions per revenue), or progress over time, not total tons.
- Whether the shop's affiliate links make our use "commercial" under SBTi's terms; ask SBTi if so.
- Stop the monthly `alonovo-ghg-import` timer until a replacement is chosen (`deploy/systemd/`).

## Done when

A Planet finding that compares companies fairly regardless of size, from a source we may use, imported on a schedule
with exact links, and `ghg_emissions` (or its replacement) published again.
