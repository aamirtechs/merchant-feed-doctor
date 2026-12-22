# merchant-feed-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/merchant-feed-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/merchant-feed-doctor/issues)

A zero-dependency Python CLI that audits a Google
Merchant Center product feed file (TSV or CSV) offline,
before upload, and catches the problems that cause
disapprovals or limited eligibility: missing required
attributes, duplicate ids, bad GTIN lengths and check
digits, barcodes corrupted into scientific notation by
a spreadsheet, duplicate barcodes across variants,
malformed prices and sale prices, missing brand or
product identifiers, invalid availability, condition
and identifier_exists values, broken links, orphan
variant groups, duplicate variants, expired offers and
sale windows, promotional or all-caps titles, HTML in
descriptions, missing category, product type, shipping
and extra images, and apparel rows missing gender,
age group, color or size.

Google's own diagnostics only appear inside Merchant
Center after submission, so the first time a merchant
sees a missing GTIN or a bad price format is after
products are already disapproved. The hosted feed
platforms fix this with a monthly subscription and
store access. This tool is the preflight check you run
on the file itself: no account, no API key, no network,
and it drops into CI with --fail-on.

## Install

Requires Python 3.9 or newer. No dependencies beyond
the standard library.

```bash
pip install merchant-feed-doctor
```

Or run it straight from the source checkout:

```bash
python3 merchant_feed_doctor.py samples/sample.tsv --today 2026-12-11
```

## Input format

One feed file, TSV or CSV. The delimiter is
auto-detected from the header line: tab wins if
present, else comma. --delimiter overrides it and also
accepts semicolon. Header names are Google attribute
names, case-insensitive, and surrounding brackets are
tolerated, so id, [id] and ID all work. UTF-8 with an
optional BOM. One row per offer. Quoted commas inside
a CSV description parse correctly, and blank rows are
skipped and counted as info.

Required columns (the run exits 2 naming any that are
absent): id, title, description, link, image_link,
availability, price.

Optional columns recognised: brand, gtin, mpn,
identifier_exists, condition, sale_price,
sale_price_effective_date, google_product_category,
product_type, item_group_id, color, size, gender,
age_group, material, pattern, additional_image_link,
shipping, shipping_weight, tax, custom_label_0 to
custom_label_4, availability_date, expiration_date,
adult, multipack, is_bundle, unit_pricing_measure,
unit_pricing_base_measure. Unknown columns are listed
once as info, never an error.

Meta-style headers may also use these aliases:

| Canonical column | Accepted aliases |
|---|---|
| id | product_id, retailer_id |
| link | url |
| image_link | image_url |
| gtin | ean, upc, barcode |

If several columns refer to the same attribute, the
canonical header wins regardless of position. If all
matching headers have the same priority, the first
column wins. Skipped duplicates are reported as info.

## Checks

Every finding carries the row number, the product id,
the severity, the check code, a plain message and a
fix hint.

| Code | Severity | What it means |
| ---- | -------- | ------------- |
| missing_required_value | error | id, title, description, link, image_link, availability or price is blank |
| duplicate_id | error | the same id on two or more rows, all row numbers listed; case and surrounding whitespace ignored |
| id_too_long | error | id over 50 characters |
| title_too_long | error | title over 150 characters |
| description_too_long | error | description over 5,000 characters |
| invalid_availability | error | availability outside in_stock, out_of_stock, preorder, backorder; spaced forms like "in stock" get an underscore fix hint |
| invalid_price_format | error | price is not a number plus an ISO 4217 code; bare numbers, currency symbols, comma decimals and zero or negative amounts are named separately |
| invalid_sale_price | error | sale_price is malformed, in a different currency, or greater than or equal to price |
| invalid_link | error | link or image_link does not start with http:// or https://, has no host, or contains spaces |
| invalid_gtin_length | error | gtin digit count outside 8, 12, 13, 14 after stripping spaces and dashes |
| invalid_gtin_format | error | gtin contains non-digit characters other than spaces and dashes |
| invalid_gtin_check_digit | error | gtin fails the standard mod-10 check digit calculation |
| scientific_notation_gtin | error | gtin looks like 8.83187E+11, the spreadsheet corruption signature; the lost digits are unrecoverable |
| duplicate_gtin | error | the same gtin on rows with different ids |
| missing_brand | error | condition is new or blank and brand is blank |
| no_identifier | error | gtin and mpn are both blank and identifier_exists is not no |
| invalid_condition | error | condition outside new, refurbished, used |
| invalid_identifier_exists | error | identifier_exists outside yes, no |
| preorder_without_date | error | availability is preorder and availability_date is blank or unparseable |
| sale_window_invalid | error | sale_price_effective_date is not an ISO 8601 start/end range, ends before it starts, or already expired against --today |
| variant_without_group | error | item_group_id present on exactly one row (orphan group) |
| duplicate_variant | error | rows sharing an item_group_id with the same color and size combination |
| missing_google_product_category | warning | google_product_category is blank |
| missing_product_type | warning | product_type is blank |
| title_all_caps | warning | over 80 percent uppercase letters in a title of 10 or more letters |
| title_promotional | warning | title contains free shipping, sale, best price, buy now, percent off or a similar promo phrase |
| description_html | warning | description contains HTML tags |
| description_short | warning | description under 50 characters |
| no_additional_images | warning | additional_image_link is blank (summarised unless --verbose) |
| image_url_suspicious | warning | image_link path has no image extension (jpg, jpeg, png, gif, webp, bmp, tif, tiff) before any query string |
| apparel_missing_attributes | warning | category or product_type mentions Apparel or Clothing and any of gender, age_group, color, size is blank (only with --apparel-check, default on) |
| missing_shipping | warning | shipping column absent or blank on the row (summarised; suppress with --no-shipping-check) |
| brand_too_long | warning | brand over 70 characters |
| mpn_too_long | warning | mpn over 70 characters |
| custom_label_gap | warning | custom_label_1 set while custom_label_0 is blank, and so on |
| expired_offer | warning | expiration_date is in the past against --today |
| invalid_expiration_date | warning | expiration_date cannot be parsed |
| preorder_date_past | warning | preorder availability_date is in the past |
| price_currency_mix | warning | more than one currency code in price, with counts per currency |
| unknown_columns | info | columns Google does not recognise, listed once |
| blank_rows | info | blank rows skipped, with a count |
| id_trailing_whitespace | info | ids carrying leading or trailing whitespace |
| availability_case | info | availability accepted case-insensitively, for example In_Stock |
| duplicate_columns | info | multiple columns map to one attribute; the canonical header wins, otherwise the first wins |

Info output also includes coverage percentages (gtin,
brand, category and every other recognised attribute
in the file), the availability split, and the price
range per currency (min, median, max over valid
prices).

The health score is 100 minus 25 times errors per row
minus 5 times warnings per row, floored at 0, where
errors and warnings count affected rows, so a
summarised warning on 40 rows weighs 40 rows, not one
finding. The formula is printed in every report. The
verdict is FAIL when any error is found, WARN when
there are warnings but no errors, and PASS otherwise.

## Flags

```text
positional feed file (TSV or CSV)
--format text|json|csv  output format (default: text)
--json                  shortcut for --format json
--delimiter auto|tab|comma|semicolon
                        delimiter (default: auto)
--today YYYY-MM-DD      date for expiry and sale window
                        checks (default: system date)
--apparel-check         check apparel attributes
                        (default: on)
--no-apparel-check      skip the apparel check
--shipping-check        check shipping presence
                        (default: on)
--no-shipping-check     skip the shipping check, for
                        merchants who set shipping in
                        account settings
--max-examples N        example findings per check code
                        in text mode (default: 3)
--fail-on error|warning|never
                        lowest severity that exits 1
                        (default: error)
--check                 exit 1 on errors (same as
                        --fail-on error, the default)
--strict                exit 1 on warnings too (same as
                        --fail-on warning)
--verbose               expand summarised warnings (no
                        additional images, missing
                        shipping) into per-row findings
--out PATH              write the report to a file
```

Exit codes: 0 clean at the fail level, 1 findings at
or above the fail level, 2 file or usage error
(missing file, missing required column, empty file,
header-only file, bad --today).

With --format json the report is one JSON object with
summary, findings_by_code, coverage,
availability_split, price_ranges, top_fixes and the
full findings array. With --format csv the findings
come out as CSV for spreadsheet fixing, one row per
finding with row, rows, id, severity, code, message,
fix and affected_rows columns.

## Example: dirty sample

samples/sample.tsv has 27 rows seeded to exercise
every error check at least once: a blank title, a
duplicate id, an over-long id, title and description,
spaced availability, a dollar-sign price and a comma
decimal price, a sale price equal to the price, a
schemeless link, a short GTIN, a bad check digit, a
scientific-notation GTIN, a shared barcode, a missing
brand, a missing identifier, a bad condition and
identifier_exists, a preorder with no date, an expired
sale window, an orphan variant group, a duplicate
variant and a non-digit GTIN. Real output from
running `python3 merchant_feed_doctor.py
samples/sample.tsv --today 2026-12-11` (exit code 1),
first part; the full report continues with the
coverage table, availability split, price ranges and
example findings with fix hints:

```text
merchant-feed-doctor 1.0.0
file: samples/sample.tsv
rows: 27
distinct ids: 26
delimiter: tab
columns found: id, title, description, link, image_link, availability, price, brand, gtin, mpn, identifier_exists, condition, sale_price, sale_price_effective_date, google_product_category, product_type, item_group_id, color, size, gender, age_group, additional_image_link, shipping, custom_label_0, custom_label_1, availability_date, expiration_date
today: 2026-12-11

Headline:
errors         26
warnings       1
info           1
health score   75.7 / 100
health formula 100 - 25 x errors/rows - 5 x warnings/rows, floored at 0 (errors and warnings count affected rows)
verdict        FAIL

Findings by check code (count = affected rows):
code                                 severity  count   % rows  example ids
duplicate_gtin                       error         2    7.41%  SKU-013, SKU-014
duplicate_id                         error         2    7.41%  SKU-001
duplicate_variant                    error         2    7.41%  SKU-022, SKU-023
invalid_price_format                 error         2    7.41%  SKU-007, SKU-025
description_too_long                 error         1    3.70%  SKU-005
id_too_long                          error         1    3.70%  XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
invalid_availability                 error         1    3.70%  SKU-006
invalid_condition                    error         1    3.70%  SKU-017
invalid_gtin_check_digit             error         1    3.70%  SKU-011
invalid_gtin_format                  error         1    3.70%  SKU-024
invalid_gtin_length                  error         1    3.70%  SKU-010
invalid_identifier_exists            error         1    3.70%  SKU-018
invalid_link                         error         1    3.70%  SKU-009
invalid_sale_price                   error         1    3.70%  SKU-008
missing_brand                        error         1    3.70%  SKU-015
missing_required_value               error         1    3.70%  SKU-002
no_identifier                        error         1    3.70%  SKU-016
preorder_without_date                error         1    3.70%  SKU-019
sale_window_invalid                  error         1    3.70%  SKU-020
scientific_notation_gtin             error         1    3.70%  SKU-012
title_too_long                       error         1    3.70%  SKU-004
variant_without_group                error         1    3.70%  SKU-021
title_all_caps                       warning       1    3.70%  SKU-004
availability_case                    info          1    3.70%  SKU-026

Top fixes:
1. duplicate_gtin: the same gtin sits on rows with different ids (2 row(s), 7.41%)
2. duplicate_id: the same id appears on more than one row (2 row(s), 7.41%)
3. duplicate_variant: variants in one group share color and size (2 row(s), 7.41%)
4. invalid_price_format: price is not a number plus a currency code (2 row(s), 7.41%)
5. description_too_long: description is over 5,000 characters (1 row(s), 3.70%)

Coverage:
attribute                     present  percent
```

## Example: warnings only

samples/warnings-only.tsv has 6 rows with warnings but
no errors: missing category and product type, an
all-caps title, a short description, a promotional
title, HTML in a description, an extensionless image
URL, no extra images, no shipping, an apparel row
missing all four apparel attributes, an over-long
brand and mpn, a custom label gap, an expired offer
and a second currency. It exits 0 by default and 1
with --strict. Real output headline from
`python3 merchant_feed_doctor.py
samples/warnings-only.tsv --today 2026-12-11`:

```text
merchant-feed-doctor 1.0.0
file: samples/warnings-only.tsv
rows: 6
distinct ids: 6
delimiter: tab
columns found: id, title, description, link, image_link, availability, price, brand, gtin, mpn, identifier_exists, condition, sale_price, sale_price_effective_date, google_product_category, product_type, item_group_id, color, size, gender, age_group, additional_image_link, shipping, custom_label_0, custom_label_1, availability_date, expiration_date
today: 2026-12-11

Headline:
errors         0
warnings       15
info           0
health score   87.5 / 100
health formula 100 - 25 x errors/rows - 5 x warnings/rows, floored at 0 (errors and warnings count affected rows)
verdict        WARN

Findings by check code (count = affected rows):
```

## Example: clean sample

samples/clean.tsv has 20 complete rows. It scores a
health score of 100.0, verdict PASS, no findings, and
exits 0:

```bash
python3 merchant_feed_doctor.py samples/clean.tsv --today 2026-12-11
```

## Judgment calls

* Availability, condition and identifier_exists match
  case-insensitively. In_Stock is accepted with an
  info note, not an error. The spaced forms (in stock,
  out of stock, pre order, back order) are errors with
  an underscore fix hint, because Google rejects them.
* Duplicate ids compare case-insensitively and ignore
  surrounding whitespace, so ABC and abc with a trailing
  space are one duplicate, and the whitespace is also
  reported as info. Ids are otherwise kept as text, so
  a leading-zero GTIN is never mangled.
* A missing brand, gtin or mpn column counts as blank
  on every row for the missing_brand and no_identifier
  checks, because Google judges the submitted values,
  not the file shape. Missing category, product type,
  shipping and additional images behave the same way;
  use --no-shipping-check when shipping lives in
  account settings.
* Counts in the findings table, the severity totals
  and the health score are affected rows, not finding
  entries. A duplicate id on two rows counts 2, and a
  summarised warning counts every row it covers. The
  one exception is price_currency_mix, a file-level
  warning counted once.
* Length limits measure the stripped value. A title of
  exactly 150 characters passes, 151 fails; the same
  boundary rule holds for id (50), description (5,000)
  and brand and mpn (70). A description of exactly 50
  characters is not short, and a title at exactly 80
  percent uppercase is not all-caps.
* Prices accept one or two decimal places or a whole
  number, plus a three-letter currency code matched
  case-insensitively and normalised to uppercase. A
  sale price in a different currency than the price is
  an error, and a sale price equal to the price is an
  error; one cent below passes.
* GTINs tolerate spaces and dashes, which are stripped
  before the length and check digit tests. Any other
  non-digit character is invalid_gtin_format, separate
  from the length and check digit codes.
* A preorder availability_date in the past is a warning
  (preorder_date_past), not an error; blank or
  unparseable is the error. An expiration_date equal to
  --today has not expired yet; an unparseable one is a
  warning (invalid_expiration_date).
* Variants sharing an item_group_id must differ by
  color or size, compared case-insensitively. Two rows
  in one group with both color and size blank count as
  a duplicate variant.
* The promotional title check matches whole phrases, so
  wholesale does not trip the sale rule.
* --check and --strict are aliases for --fail-on error
  and --fail-on warning. Errors fail the run by
  default; pass --fail-on never for a report-only run.

## Tests

```bash
python3 -m unittest discover -s tests
```

101 tests cover every check, the boundary cases
(length limits at the limit and one over, GTIN-8, 12,
13 and 14 with valid and invalid check digits, price
forms, sale price one cent below and equal), the input
formats (TSV, CSV with quoted commas, BOM, bracket and
uppercase headers, semicolon override, blank lines),
and the sample files and exit codes.

## License

MIT. See LICENSE.
