# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add XML feed input support

Title: Support Google Merchant Center XML feed files

Description: Merchant Center also accepts XML feeds
(RSS 2.0 with the `g:` namespace, and Atom). Add XML
input detection so the same checks run on an XML feed:
when the file starts with an XML declaration or a
`<rss` or `<feed` tag, parse it with
`xml.etree.ElementTree` from the standard library, map
each item or entry to a row using the local tag names
(`g:id` becomes `id`, `g:image_link` becomes
`image_link`, and so on), and feed the rows into the
existing audit. The header block prints `delimiter:
xml`. A malformed XML file exits 2 with the parse
error. No new dependencies.

Difficulty: Medium

Acceptance criteria: a small XML fixture with one
clean item and one item missing a price reports the
missing_required_value error for the second item and
exits 1; the TSV and CSV samples are unchanged; a test
covers the XML fixture and a malformed XML file
exiting 2; README documents XML input.

## 2. Add an image dimension check from a local image folder

Title: Check image dimensions from a local folder

Description: Google began warning on images under
500 x 500 pixels in April 2026, with enforcement
planned from 31 January 2027, but a feed file alone
does not carry image sizes. Add a `--images DIR` flag:
for each row, look for a file in DIR whose name matches
the basename of image_link, read its pixel dimensions
from the file header (PNG, JPEG, GIF and WebP headers
can all be parsed with the standard library, no Pillow
needed), and warn with a new `image_too_small` code
when either side is under 500 pixels. Rows whose image
is not in the folder are counted once as info, not
warned per row. Without --images nothing changes.

Difficulty: Medium

Acceptance criteria: a generated 400 x 600 PNG in a
temp folder produces one image_too_small warning
naming the row and the size; a 1000 x 1000 PNG passes;
a row with no matching file is counted in the info
note only; the clean sample without --images is
unchanged; tests generate the PNG fixtures in code;
README documents the flag and the 500 pixel rule.

## 3. Add Meta catalog column aliases

Title: Accept Meta catalog column names as aliases

Description: Merchants often keep one catalog file for
both Google and Meta, and Meta uses different column
names for the same data: `image_link` matches, but
Meta wants `availability` values like `in stock`,
`condition` values like `new`, `brand`, `gtin` under
the name `gtin` or `ean`, and `item_group_id` for
variants. Add an alias map applied at header parsing:
`ean`, `upc` and `barcode` map to `gtin`,
`product_id` and `retailer_id` map to `id`, `url` maps
to `link`, and `image_url` maps to `image_link`. When
both an alias and the canonical name are present, the
canonical column wins and the alias is reported as a
duplicate column info finding. Unknown columns that
match no alias stay info as today.

Difficulty: Easy

Acceptance criteria: a CSV using retailer_id, url,
image_url and barcode headers audits with no missing
required column error; a file with both gtin and
barcode keeps the gtin column and reports the
duplicate; the existing samples are unchanged; tests
cover both cases; README lists the aliases.

## 4. Add a --fix mode for safe fixes only

Title: Add --fix to write a corrected copy for safe fixes

Description: Add a `--fix PATH` flag that writes a
corrected copy of the feed applying only fixes that
cannot change meaning: availability spaced forms
become the underscore form (`in stock` becomes
`in_stock`), availability, condition and
identifier_exists are lowercased, ids are trimmed of
surrounding whitespace, and gtin spaces and dashes are
removed. Nothing else is touched: prices, titles,
missing values and duplicate ids are reported, never
rewritten. The output keeps the input delimiter and
column order, the report still describes the original
file, and a short change log (row, field, before,
after) prints after the report or goes to stderr when
the report format is json or csv. Refuse to write over
the input file itself, exiting 2.

Difficulty: Easy

Acceptance criteria: running --fix on a feed with
`in stock`, an id with a trailing space and a dashed
GTIN writes a copy where all three are corrected and
re-auditing the copy shows those findings gone; the
dirty sample copy still reports its remaining errors;
--fix pointing at the input path exits 2; tests cover
the corrections and the refusal; README documents
exactly which fixes are applied and which are not.
