# Review: live sites

Test, do not change. https://alonovo.cooperation.org and https://shoppingforabetter.world

1. Both sites load with no script errors, at phone width (390 px) and desktop; no horizontal scroll on phones.
2. The same company shows the same grade on both sites, in `GET /api/companies/<ticker>/` (`overall_grade`)
   and `POST /api/scan/` (`{"barcode": "..."}`): check Costco (A, curve off B-), Altria (D+), CoreCivic, GEO,
   Palantir, Avelo (F), and 10 random companies.
3. Every source link opened from a grade goes to a page that exists and says what the finding says.
4. ICE labels on the shop open the contracts with working usaspending.gov links.
5. Search, barcode lookup, lists and share links on the shop work.
6. Prices: none shown unless read from the store within a day.

A headless browser is available: Playwright in `~/.npm/_npx/*/node_modules/playwright-core` with
`~/.cache/ms-playwright/chromium_headless_shell-*`. Report what fails, with the URL and a screenshot path.
