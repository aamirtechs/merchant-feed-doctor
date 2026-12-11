# Changelog

## 1.0.0 - 2026-12-11

Initial release.

* Offline preflight audit of a Google Merchant Center
  product feed file, TSV or CSV with delimiter
  auto-detection (tab wins if the header line contains
  a tab, else comma) and a --delimiter override that
  also accepts semicolon. Header names are
  case-insensitive and tolerate surrounding brackets,
  so id, [id] and ID all work. UTF-8 with an optional
  BOM, quoted commas in CSV descriptions, and blank
  rows skipped and counted as info. A missing required
  column (id, title, description, link, image_link,
  availability, price), an empty file and a header-only
  file all exit 2 naming the problem.
* Error checks: blank required values, duplicate ids
  (case and surrounding whitespace ignored, all row
  numbers listed), id over 50, title over 150 and
  description over 5,000 characters, invalid
  availability with an underscore fix hint for spaced
  forms, price format (bare numbers, currency symbols,
  comma decimals and zero or negative amounts named
  separately), sale price malformed, in another
  currency or not below price, link and image_link not
  a clean http(s) URL, GTIN length outside 8, 12, 13
  and 14, non-digit GTINs, GTIN check digit failures,
  scientific-notation GTINs flagged as unrecoverable,
  the same GTIN on rows with different ids, missing
  brand on new products, no gtin and no mpn without
  identifier_exists set to no, invalid condition and
  identifier_exists, preorder without a usable
  availability_date, sale windows that are not a live
  ISO 8601 range, orphan item_group_id values, and
  duplicate variants sharing color and size.
* Warning checks: missing google_product_category and
  product_type, all-caps and promotional titles, HTML
  and short descriptions, no additional images and
  missing shipping (both summarised unless --verbose,
  shipping suppressible with --no-shipping-check),
  extensionless image URLs, apparel rows missing
  gender, age_group, color or size (suppressible with
  --no-apparel-check), brand and mpn over 70
  characters, custom label gaps, expired offers,
  unparseable expiration dates, preorder dates in the
  past, and more than one currency in the file with
  counts per currency. Info covers unknown and
  duplicate columns, blank rows, id whitespace and
  non-lowercase availability.
* Report: header block with rows, distinct ids,
  delimiter, columns found and a health score (100
  minus 25 times errors per row minus 5 times warnings
  per row, floored at 0, formula printed), findings by
  check code with count, percent of rows and example
  ids, severity totals, a top five fix list, a coverage
  table, the availability split, price ranges per
  currency (min, median, max), and example findings
  with fix hints capped by --max-examples. Counts are
  affected rows, so summarised warnings weigh every
  row they cover.
* Text, --format json (or --json) and --format csv
  output, --out file output, --today for deterministic
  expiry and sale window checks, and a --fail-on
  error|warning|never gate (default error, --check and
  --strict as aliases) with exit codes 0, 1 and 2.
* Sample files: a 27 row dirty feed exercising every
  error code, a clean 20 row feed scoring 100, and a
  6 row warnings-only feed. 101 unit tests cover every
  check and the boundary cases.
* Zero dependencies, Python 3.9 or newer.
