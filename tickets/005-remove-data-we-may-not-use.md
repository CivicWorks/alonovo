# 005: Take out data we are not allowed to use

Follows Taiga story 51 (one source of truth), which left this out on purpose. Permissions read 2026-12-30 are in
story 48: https://marten.linkedtrust.us/p/alonovo/board?story=48

## What is still in, 2026-12-31

| Source | In the database | Shown and counted |
|---|---|---|
| Green America | value `green_america_certified`, 26 snapshots | alonovo.cooperation.org: shown and counted. shoppingforabetter.world: hidden and not counted (`NOT_ALLOWED` in `backend/core/views_shop.py`). Counting it changes no overall grade today. |
| B Lab | value `b_corp_certified`, 19 snapshots | Both sites. Terms page not read (it refused the request). |
| PETA cruelty-free | value `cruelty_free`, 55 snapshots | Both sites. No terms found. |
| Best sellers from brands' stores | not loaded (`bestsellers.jsonl` in alonovo-shop, 114 products) | Neither. Store terms not checked. |

Green America terms: "any robot, spider, or other automatic device, or manual process to monitor or copy our web
pages or the information contained therein without our prior written permission" (https://greenamerica.org/terms-and-conditions).
Asking them is story 41: https://marten.linkedtrust.us/p/alonovo/board?story=41

## To do

- Decide per source: take out, or keep with written permission.
- One switch per source, read by `core/grading.py` and both sites, instead of the shop-only `NOT_ALLOWED` set.
- Claims are never deleted: a source that is taken out stops showing and counting.

## Done when

Nothing we may not use is shown or counted on either site, and `/api/scan/` gives the same grade as both sites.
