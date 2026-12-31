# 006: Claims that do not meet the provenance rules

Found by the provenance review (`prompts/review_provenance.md`) on 2026-12-31. Rules: `CLAUDE.md`, "Adding New Data".
Read-only counts from the live database; claims are never edited or deleted, so each fix is new claims plus
recomputed snapshots.

## Grades not backed by their claims (fix first)

- **ESG, 20 snapshots on S&P Global claims:** the snapshot shows a Sustainalytics-style risk number that is in no
  claim, and an S&P score (higher is better) is graded with risk thresholds (lower is better). 17 grades do not
  follow from their claims (Coca-Cola shows B, its claim gives F; Costco B vs D; Apple B vs C). Give S&P its own
  value or rule, or leave it out.
- **Tesla, `urn:alonovo:2026:tsla:exec-ethics`:** an F overall from a claim with source `https://www.usaid.gov/`,
  no statement and an opinion as its label. Needs a sourced claim or removal of the finding.

## Not from the publisher

- **ESG, 245 claims** cite `https://github.com/sburstein/ESG-Stock-Data`, a 2021 copy of Yahoo/Sustainalytics data.

## Home page instead of the page with the fact (80 snapshots rest only on these)

| Type | Claims | Source |
|---|---|---|
| CRUELTY_FREE_STATUS | 55 | `crueltyfree.peta.org/` |
| LOBBYING_SPEND | 20 | `opensecrets.org/` |
| ICE_CONTRACT, unit `million_usd` (older import) | 9 | `usaspending.gov/` (now superseded by `import_ice_awards` for all but history) |
| ICE_COLLABORATOR | 3 | `alonovo.cooperation.org/` (Avelo and Target now also link news stories) |
| STOOD_UP | 1 | `alonovo.cooperation.org/` |
| EXEC_ETHICS_SCORE | 1 | `usaid.gov/` |
| CAGE_FREE_PERCENT | 9 | `eggtrack.com/en/` |
| LGBTQ_EQUALITY_SCORE | 48 | the general CEI page, not the company's |

## Missing fields

- No `statement`: 402 (ESG 265, PETA 55, HRC 48, BBFAW 13, EggTrack 9, older ICE_CONTRACT 9, ICE detention 2, exec ethics 1).
- No `effective_date`: 28 (Green America 26, `urn:alonovo:b_corp:546`, `urn:alonovo:tobacco:mo`).

## Done when

The provenance review finds no grade that does not follow from its claims, and every claim links to the page with
the fact, says what was found and when.
