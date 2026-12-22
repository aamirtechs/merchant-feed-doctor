import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import merchant_feed_doctor as mfd

TODAY = date(2026, 12, 11)
SAMPLES = Path(__file__).resolve().parent.parent / "samples"

COLUMNS = [
    "id", "title", "description", "link", "image_link", "availability",
    "price", "brand", "gtin", "mpn", "identifier_exists", "condition",
    "sale_price", "sale_price_effective_date", "google_product_category",
    "product_type", "item_group_id", "color", "size", "gender",
    "age_group", "additional_image_link", "shipping", "custom_label_0",
    "custom_label_1", "availability_date", "expiration_date",
]

_counter = [0]


def clean_row(**overrides):
    _counter[0] += 1
    n = _counter[0]
    payload = "5901234%05d" % n
    row = {name: "" for name in COLUMNS}
    row.update(
        id="SKU-%d" % n,
        title="Stoneware Mug Number %d in Matte Blue" % n,
        description=("A sturdy stoneware mug with a matte glaze, a wide "
                     "handle and a 350 ml capacity for daily coffee."),
        link="https://shop.example.com/products/mug-%d" % n,
        image_link="https://shop.example.com/images/mug-%d.jpg" % n,
        availability="in_stock",
        price="15.00 USD",
        brand="Kiln House",
        gtin=payload + mfd.gtin_check_digit(payload),
        identifier_exists="yes",
        condition="new",
        google_product_category="Home & Garden > Kitchen > Mugs",
        product_type="Home > Kitchen > Mugs",
        additional_image_link="https://shop.example.com/images/mug-%d-side.jpg" % n,
        shipping="US::Standard:4.99 USD",
        custom_label_0="mugs",
    )
    row.update(overrides)
    return row


class FeedTestCase(unittest.TestCase):
    def audit_rows(self, rows, columns=COLUMNS, delimiter="\t", **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "feed.tsv"
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=columns,
                                        delimiter=delimiter,
                                        extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow(row)
            return mfd.audit_file(str(path), today=TODAY, **kwargs)

    def audit_text(self, text, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "feed.txt"
            if isinstance(text, bytes):
                path.write_bytes(text)
            else:
                path.write_text(text, encoding="utf-8")
            return mfd.audit_file(str(path), today=TODAY, **kwargs)

    def codes(self, report):
        return [f["code"] for f in report["findings"]]

    def assert_code(self, report, code):
        self.assertIn(code, self.codes(report),
                      "expected %s in %s" % (code, self.codes(report)))

    def assert_no_code(self, report, code):
        self.assertNotIn(code, self.codes(report))


class TestCleanBaseline(FeedTestCase):
    def test_clean_row_has_no_findings(self):
        report = self.audit_rows([clean_row()])
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"]["health_score"], 100.0)
        self.assertEqual(report["summary"]["verdict"], "PASS")


class TestRequiredAndLengths(FeedTestCase):
    def test_each_required_blank_is_error(self):
        for name in mfd.REQUIRED_COLUMNS:
            with self.subTest(column=name):
                report = self.audit_rows([clean_row(**{name: ""})])
                self.assert_code(report, "missing_required_value")

    def test_id_boundary_50_passes_51_fails(self):
        self.assert_no_code(self.audit_rows([clean_row(id="x" * 50)]),
                            "id_too_long")
        self.assert_code(self.audit_rows([clean_row(id="x" * 51)]),
                         "id_too_long")

    def test_title_boundary_150_passes_151_fails(self):
        self.assert_no_code(self.audit_rows([clean_row(title="t" * 150)]),
                            "title_too_long")
        self.assert_code(self.audit_rows([clean_row(title="t" * 151)]),
                         "title_too_long")

    def test_description_boundary_5000_passes_5001_fails(self):
        self.assert_no_code(
            self.audit_rows([clean_row(description="d" * 5000)]),
            "description_too_long")
        self.assert_code(
            self.audit_rows([clean_row(description="d" * 5001)]),
            "description_too_long")

    def test_brand_boundary_70_passes_71_warns(self):
        self.assert_no_code(self.audit_rows([clean_row(brand="b" * 70)]),
                            "brand_too_long")
        self.assert_code(self.audit_rows([clean_row(brand="b" * 71)]),
                         "brand_too_long")

    def test_mpn_boundary_70_passes_71_warns(self):
        self.assert_no_code(self.audit_rows([clean_row(mpn="m" * 70)]),
                            "mpn_too_long")
        self.assert_code(self.audit_rows([clean_row(mpn="m" * 71)]),
                         "mpn_too_long")

    def test_description_short_boundary(self):
        self.assert_code(self.audit_rows([clean_row(description="d" * 49)]),
                         "description_short")
        self.assert_no_code(self.audit_rows([clean_row(description="d" * 50)]),
                            "description_short")


class TestDuplicates(FeedTestCase):
    def test_duplicate_id_lists_all_rows(self):
        report = self.audit_rows([clean_row(id="DUP"), clean_row(id="DUP")])
        finding = [f for f in report["findings"]
                   if f["code"] == "duplicate_id"][0]
        self.assertEqual(finding["rows"], [2, 3])
        self.assertEqual(finding["affected_rows"], 2)

    def test_duplicate_id_differing_by_case(self):
        report = self.audit_rows([clean_row(id="Abc"), clean_row(id="aBC")])
        self.assert_code(report, "duplicate_id")

    def test_duplicate_id_differing_by_trailing_space(self):
        report = self.audit_rows([clean_row(id="ABC"), clean_row(id="ABC ")])
        self.assert_code(report, "duplicate_id")
        self.assert_code(report, "id_trailing_whitespace")

    def test_duplicate_gtin_different_ids(self):
        gtin = "5901234123457"
        report = self.audit_rows([clean_row(gtin=gtin),
                                  clean_row(gtin=gtin)])
        self.assert_code(report, "duplicate_gtin")

    def test_same_gtin_same_id_is_not_duplicate_gtin(self):
        gtin = "5901234123457"
        report = self.audit_rows([clean_row(id="A", gtin=gtin),
                                  clean_row(id="A", gtin=gtin)])
        self.assert_no_code(report, "duplicate_gtin")
        self.assert_code(report, "duplicate_id")


class TestAvailability(FeedTestCase):
    def test_spaced_form_flagged_with_underscore_hint(self):
        report = self.audit_rows([clean_row(availability="in stock")])
        finding = [f for f in report["findings"]
                   if f["code"] == "invalid_availability"][0]
        self.assertIn("in_stock", finding["fix"])

    def test_case_accepted_with_info_note(self):
        report = self.audit_rows([clean_row(availability="In_Stock")])
        self.assert_no_code(report, "invalid_availability")
        self.assert_code(report, "availability_case")

    def test_unknown_availability(self):
        report = self.audit_rows([clean_row(availability="soon")])
        self.assert_code(report, "invalid_availability")

    def test_all_valid_values_pass(self):
        for value in ("in_stock", "out_of_stock", "backorder"):
            with self.subTest(value=value):
                report = self.audit_rows([clean_row(availability=value)])
                self.assert_no_code(report, "invalid_availability")


class TestPrice(FeedTestCase):
    def test_valid_price_forms(self):
        for value in ("15 USD", "15.00 USD", "15.5 EUR", "0.01 USD"):
            with self.subTest(value=value):
                report = self.audit_rows([clean_row(price=value)])
                self.assert_no_code(report, "invalid_price_format")

    def test_invalid_price_forms(self):
        for value in ("15,00 EUR", "$15.00", "0.00 USD", "15", "-5.00 USD",
                      "15.000 USD", "USD 15.00"):
            with self.subTest(value=value):
                report = self.audit_rows([clean_row(price=value)])
                self.assert_code(report, "invalid_price_format")

    def test_comma_decimal_message_names_the_fix(self):
        report = self.audit_rows([clean_row(price="15,00 EUR")])
        finding = [f for f in report["findings"]
                   if f["code"] == "invalid_price_format"][0]
        self.assertIn("comma", finding["message"])

    def test_sale_price_equal_to_price_is_error(self):
        report = self.audit_rows([clean_row(price="20.00 USD",
                                            sale_price="20.00 USD")])
        self.assert_code(report, "invalid_sale_price")

    def test_sale_price_one_cent_below_passes(self):
        report = self.audit_rows([clean_row(price="20.00 USD",
                                            sale_price="19.99 USD")])
        self.assert_no_code(report, "invalid_sale_price")

    def test_sale_price_malformed(self):
        report = self.audit_rows([clean_row(sale_price="cheap")])
        self.assert_code(report, "invalid_sale_price")

    def test_sale_price_currency_mismatch(self):
        report = self.audit_rows([clean_row(price="20.00 USD",
                                            sale_price="10.00 EUR")])
        self.assert_code(report, "invalid_sale_price")

    def test_currency_mix_warning_with_counts(self):
        report = self.audit_rows([clean_row(price="10.00 USD"),
                                  clean_row(price="10.00 EUR")])
        finding = [f for f in report["findings"]
                   if f["code"] == "price_currency_mix"][0]
        self.assertIn("EUR 1", finding["message"])
        self.assertIn("USD 1", finding["message"])

    def test_single_currency_no_mix_warning(self):
        report = self.audit_rows([clean_row(), clean_row()])
        self.assert_no_code(report, "price_currency_mix")


class TestLinks(FeedTestCase):
    def test_link_without_scheme(self):
        report = self.audit_rows(
            [clean_row(link="shop.example.com/products/mug")])
        self.assert_code(report, "invalid_link")

    def test_link_with_spaces(self):
        report = self.audit_rows(
            [clean_row(link="https://shop.example.com/my mug")])
        self.assert_code(report, "invalid_link")

    def test_image_link_ftp_scheme(self):
        report = self.audit_rows(
            [clean_row(image_link="ftp://shop.example.com/mug.jpg")])
        self.assert_code(report, "invalid_link")

    def test_http_link_passes(self):
        report = self.audit_rows(
            [clean_row(link="http://shop.example.com/products/mug")])
        self.assert_no_code(report, "invalid_link")

    def test_image_without_extension_warns(self):
        report = self.audit_rows(
            [clean_row(image_link="https://shop.example.com/images/mug")])
        self.assert_code(report, "image_url_suspicious")

    def test_image_extension_before_query_string_passes(self):
        report = self.audit_rows([clean_row(
            image_link="https://shop.example.com/images/mug.jpg?v=2")])
        self.assert_no_code(report, "image_url_suspicious")


class TestGtin(FeedTestCase):
    VALID = {
        8: "96385074",
        12: "036000291452",
        13: "5901234123457",
        14: "10036000291459",
    }

    def test_valid_gtins_all_sizes(self):
        for size, gtin in self.VALID.items():
            with self.subTest(size=size):
                report = self.audit_rows([clean_row(gtin=gtin)])
                self.assert_no_code(report, "invalid_gtin_check_digit")
                self.assert_no_code(report, "invalid_gtin_length")

    def test_invalid_check_digit_all_sizes(self):
        for size, gtin in self.VALID.items():
            bad = gtin[:-1] + str((int(gtin[-1]) + 1) % 10)
            with self.subTest(size=size):
                report = self.audit_rows([clean_row(gtin=bad)])
                self.assert_code(report, "invalid_gtin_check_digit")

    def test_gtin_with_spaces_and_dashes(self):
        report = self.audit_rows([clean_row(gtin="5901 234-1234 57")])
        self.assert_no_code(report, "invalid_gtin_check_digit")
        self.assert_no_code(report, "invalid_gtin_length")

    def test_leading_zero_gtin_preserved(self):
        report = self.audit_rows([clean_row(gtin="036000291452")])
        self.assert_no_code(report, "invalid_gtin_check_digit")

    def test_gtin_bad_length(self):
        for gtin in ("1234567", "123456789", "12345678901",
                     "123456789012345"):
            with self.subTest(gtin=gtin):
                report = self.audit_rows([clean_row(gtin=gtin)])
                self.assert_code(report, "invalid_gtin_length")

    def test_gtin_non_digit(self):
        report = self.audit_rows([clean_row(gtin="59012341234AB")])
        self.assert_code(report, "invalid_gtin_format")

    def test_scientific_notation_gtin(self):
        report = self.audit_rows([clean_row(gtin="8.83187E+11")])
        finding = [f for f in report["findings"]
                   if f["code"] == "scientific_notation_gtin"][0]
        self.assertIn("unrecoverable", finding["fix"])
        self.assert_no_code(report, "invalid_gtin_length")


class TestIdentifiersAndBrand(FeedTestCase):
    def test_missing_brand_new_condition(self):
        report = self.audit_rows([clean_row(brand="")])
        self.assert_code(report, "missing_brand")

    def test_missing_brand_blank_condition(self):
        report = self.audit_rows([clean_row(brand="", condition="")])
        self.assert_code(report, "missing_brand")

    def test_used_without_brand_passes(self):
        report = self.audit_rows([clean_row(brand="", condition="used")])
        self.assert_no_code(report, "missing_brand")

    def test_no_identifier_blank_identifier_exists(self):
        report = self.audit_rows([clean_row(gtin="", mpn="",
                                            identifier_exists="")])
        self.assert_code(report, "no_identifier")

    def test_identifier_exists_no_passes_without_identifiers(self):
        report = self.audit_rows([clean_row(gtin="", mpn="",
                                            identifier_exists="no")])
        self.assert_no_code(report, "no_identifier")

    def test_mpn_alone_satisfies_identifier(self):
        report = self.audit_rows([clean_row(gtin="", mpn="MPN-1",
                                            identifier_exists="")])
        self.assert_no_code(report, "no_identifier")

    def test_invalid_condition(self):
        report = self.audit_rows([clean_row(condition="like_new")])
        self.assert_code(report, "invalid_condition")

    def test_invalid_identifier_exists(self):
        report = self.audit_rows([clean_row(identifier_exists="maybe")])
        self.assert_code(report, "invalid_identifier_exists")


class TestDates(FeedTestCase):
    def test_preorder_future_date_passes(self):
        report = self.audit_rows([clean_row(availability="preorder",
                                            availability_date="2027-01-15")])
        self.assert_no_code(report, "preorder_without_date")
        self.assert_no_code(report, "preorder_date_past")

    def test_preorder_blank_date_is_error(self):
        report = self.audit_rows([clean_row(availability="preorder")])
        self.assert_code(report, "preorder_without_date")

    def test_preorder_unparseable_date_is_error(self):
        report = self.audit_rows([clean_row(availability="preorder",
                                            availability_date="next spring")])
        self.assert_code(report, "preorder_without_date")

    def test_preorder_past_date_warns(self):
        report = self.audit_rows([clean_row(availability="preorder",
                                            availability_date="2026-01-01")])
        self.assert_code(report, "preorder_date_past")

    def test_sale_window_valid(self):
        report = self.audit_rows([clean_row(
            sale_price="10.00 USD",
            sale_price_effective_date="2026-12-01/2026-12-31")])
        self.assert_no_code(report, "sale_window_invalid")

    def test_sale_window_datetime_range(self):
        report = self.audit_rows([clean_row(
            sale_price="10.00 USD",
            sale_price_effective_date=(
                "2026-12-01T00:00:00Z/2026-12-31T23:59:59Z"))])
        self.assert_no_code(report, "sale_window_invalid")

    def test_sale_window_expired(self):
        report = self.audit_rows([clean_row(
            sale_price="10.00 USD",
            sale_price_effective_date="2020-01-01/2020-01-31")])
        self.assert_code(report, "sale_window_invalid")

    def test_sale_window_end_before_start(self):
        report = self.audit_rows([clean_row(
            sale_price="10.00 USD",
            sale_price_effective_date="2027-02-01/2027-01-01")])
        self.assert_code(report, "sale_window_invalid")

    def test_sale_window_single_date(self):
        report = self.audit_rows([clean_row(
            sale_price="10.00 USD",
            sale_price_effective_date="2026-12-31")])
        self.assert_code(report, "sale_window_invalid")

    def test_expired_offer_past_warns(self):
        report = self.audit_rows([clean_row(expiration_date="2026-12-10")])
        self.assert_code(report, "expired_offer")

    def test_expiration_today_passes(self):
        report = self.audit_rows([clean_row(expiration_date="2026-12-11")])
        self.assert_no_code(report, "expired_offer")

    def test_expiration_unparseable_warns(self):
        report = self.audit_rows([clean_row(expiration_date="someday")])
        self.assert_code(report, "invalid_expiration_date")


class TestVariants(FeedTestCase):
    def test_orphan_group(self):
        report = self.audit_rows([clean_row(item_group_id="G1",
                                            color="Blue", size="M")])
        self.assert_code(report, "variant_without_group")

    def test_duplicate_variant_same_color_size(self):
        report = self.audit_rows([
            clean_row(item_group_id="G1", color="Blue", size="M"),
            clean_row(item_group_id="G1", color="blue", size="m"),
        ])
        self.assert_code(report, "duplicate_variant")

    def test_distinct_variants_pass(self):
        report = self.audit_rows([
            clean_row(item_group_id="G1", color="Blue", size="M"),
            clean_row(item_group_id="G1", color="Blue", size="L"),
        ])
        self.assert_no_code(report, "duplicate_variant")
        self.assert_no_code(report, "variant_without_group")


class TestWarnings(FeedTestCase):
    def test_missing_category_and_product_type(self):
        report = self.audit_rows([clean_row(google_product_category="",
                                            product_type="")])
        self.assert_code(report, "missing_google_product_category")
        self.assert_code(report, "missing_product_type")

    def test_title_all_caps(self):
        report = self.audit_rows(
            [clean_row(title="HANDMADE STONEWARE MUG FOR COFFEE")])
        self.assert_code(report, "title_all_caps")

    def test_title_exactly_80_percent_caps_passes(self):
        report = self.audit_rows([clean_row(title="ABCDEFGHab")])
        self.assert_no_code(report, "title_all_caps")

    def test_title_promotional(self):
        for title in ("Mug Free Shipping Today", "Mug 20% Off",
                      "Best Price Mug", "Mug Sale Now"):
            with self.subTest(title=title):
                report = self.audit_rows([clean_row(title=title)])
                self.assert_code(report, "title_promotional")

    def test_wholesale_is_not_promotional(self):
        report = self.audit_rows(
            [clean_row(title="Wholesale Stoneware Mug Case of 12")])
        self.assert_no_code(report, "title_promotional")

    def test_description_html(self):
        report = self.audit_rows([clean_row(
            description="<p>A sturdy stoneware mug with a matte glaze "
                        "and a wide handle for daily coffee.</p>")])
        self.assert_code(report, "description_html")

    def test_no_additional_images_summarised(self):
        rows = [clean_row(additional_image_link="") for _ in range(3)]
        report = self.audit_rows(rows)
        findings = [f for f in report["findings"]
                    if f["code"] == "no_additional_images"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["affected_rows"], 3)

    def test_no_additional_images_verbose(self):
        rows = [clean_row(additional_image_link="") for _ in range(3)]
        report = self.audit_rows(rows, verbose=True)
        findings = [f for f in report["findings"]
                    if f["code"] == "no_additional_images"]
        self.assertEqual(len(findings), 3)

    def test_apparel_missing_attributes(self):
        report = self.audit_rows([clean_row(
            google_product_category="Apparel & Accessories > Clothing",
            product_type="Clothing > Shirts")])
        finding = [f for f in report["findings"]
                   if f["code"] == "apparel_missing_attributes"][0]
        for name in ("gender", "age_group", "color", "size"):
            self.assertIn(name, finding["message"])

    def test_apparel_complete_passes(self):
        report = self.audit_rows([clean_row(
            google_product_category="Apparel & Accessories > Clothing",
            product_type="Clothing > Shirts", gender="female",
            age_group="adult", color="White", size="M")])
        self.assert_no_code(report, "apparel_missing_attributes")

    def test_apparel_check_can_be_disabled(self):
        report = self.audit_rows([clean_row(
            google_product_category="Apparel & Accessories > Clothing")],
            apparel_check=False)
        self.assert_no_code(report, "apparel_missing_attributes")

    def test_missing_shipping_summarised_and_suppressible(self):
        rows = [clean_row(shipping=""), clean_row(shipping="")]
        report = self.audit_rows(rows)
        findings = [f for f in report["findings"]
                    if f["code"] == "missing_shipping"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["affected_rows"], 2)
        report = self.audit_rows(rows, shipping_check=False)
        self.assert_no_code(report, "missing_shipping")

    def test_custom_label_gap(self):
        report = self.audit_rows([clean_row(custom_label_0="",
                                            custom_label_1="mugs")])
        self.assert_code(report, "custom_label_gap")

    def test_custom_labels_in_order_pass(self):
        report = self.audit_rows([clean_row(custom_label_0="mugs",
                                            custom_label_1="blue")])
        self.assert_no_code(report, "custom_label_gap")


class TestInputFormats(FeedTestCase):
    HEADER = ("id\ttitle\tdescription\tlink\timage_link\tavailability\t"
              "price\tbrand\tgtin\tgoogle_product_category\tproduct_type\t"
              "additional_image_link\tshipping")
    ROW = ("SKU-1\tStoneware Mug\tA sturdy stoneware mug with a matte "
           "glaze and a wide handle for daily coffee use.\t"
           "https://shop.example.com/mug\t"
           "https://shop.example.com/mug.jpg\tin_stock\t15.00 USD\t"
           "Kiln House\t5901234123457\tHome > Mugs\tHome > Mugs\t"
           "https://shop.example.com/mug-side.jpg\tUS::Standard:4.99 USD")

    def test_tsv_autodetect(self):
        report = self.audit_text(self.HEADER + "\n" + self.ROW + "\n")
        self.assertEqual(report["summary"]["delimiter"], "tab")
        self.assertEqual(report["summary"]["errors"], 0)

    def test_csv_with_quoted_commas(self):
        text = (
            "id,title,description,link,image_link,availability,price,"
            "brand,gtin,google_product_category,product_type,"
            "additional_image_link,shipping\n"
            'SKU-1,Stoneware Mug,"A sturdy mug, matte glaze, wide handle, '
            'for daily coffee at home or in the office.",'
            "https://shop.example.com/mug,"
            "https://shop.example.com/mug.jpg,in_stock,15.00 USD,"
            "Kiln House,5901234123457,Home > Mugs,Home > Mugs,"
            "https://shop.example.com/mug-side.jpg,US::Standard:4.99 USD\n")
        report = self.audit_text(text)
        self.assertEqual(report["summary"]["delimiter"], "comma")
        self.assertEqual(report["summary"]["errors"], 0)

    def test_bom_file(self):
        text = "﻿" + self.HEADER + "\n" + self.ROW + "\n"
        report = self.audit_text(text.encode("utf-8"))
        self.assertEqual(report["summary"]["rows"], 1)

    def test_bracket_and_uppercase_headers(self):
        header = self.HEADER.replace("id", "[ID]").replace(
            "title", "TITLE")
        report = self.audit_text(header + "\n" + self.ROW + "\n")
        self.assertEqual(report["summary"]["rows"], 1)
        self.assertEqual(report["summary"]["errors"], 0)

    def test_meta_header_aliases_accept_csv(self):
        for id_alias in ("product_id", "retailer_id"):
            for gtin_alias in ("ean", "upc", "barcode"):
                with self.subTest(id=id_alias, gtin=gtin_alias):
                    aliases = {"id": id_alias, "link": "url",
                               "image_link": "image_url", "gtin": gtin_alias}
                    row = clean_row()
                    report = self.audit_rows(
                        [{aliases.get(key, key): value for key, value in row.items()}],
                        columns=[aliases.get(key, key) for key in COLUMNS],
                        delimiter=",")
                    self.assertEqual(report["summary"]["errors"], 0)
                    self.assertEqual(report["summary"]["columns"], COLUMNS)
                    self.assert_no_code(report, "unknown_columns")

    def test_canonical_header_wins_in_both_positions(self):
        idx = COLUMNS.index("gtin")
        for offset in (idx, idx + 1):
            with self.subTest(offset=offset):
                columns = list(COLUMNS)
                columns.insert(offset, "barcode")
                report = self.audit_rows([clean_row(barcode="not a GTIN")],
                                         columns=columns, delimiter=",")
                self.assertEqual(report["summary"]["errors"], 0)
                self.assert_no_code(report, "unknown_columns")
                finding, = report["findings"]
                self.assertEqual(finding["code"], "duplicate_columns")
                self.assertEqual(finding["severity"], "info")
                self.assertIn("barcode", finding["message"])

    def test_first_alias_wins_without_canonical_header(self):
        columns = ["ean" if name == "gtin" else name for name in COLUMNS]
        columns.insert(columns.index("ean") + 1, "barcode")
        row = clean_row(barcode="not a GTIN")
        row["ean"] = row.pop("gtin")
        report = self.audit_rows([row], columns=columns)
        self.assertEqual(report["summary"]["errors"], 0)
        self.assert_code(report, "duplicate_columns")
        self.assert_no_code(report, "unknown_columns")

    def test_blank_trailing_lines_counted_as_info(self):
        report = self.audit_text(
            self.HEADER + "\n" + self.ROW + "\n\n\n")
        self.assertEqual(report["summary"]["rows"], 1)
        self.assertEqual(report["summary"]["blank_rows"], 2)
        self.assert_code(report, "blank_rows")

    def test_unknown_column_is_info_not_error(self):
        text = (self.HEADER + "\tinternal_note\n" + self.ROW + "\tcheck\n")
        report = self.audit_text(text)
        self.assert_code(report, "unknown_columns")
        self.assertEqual(report["summary"]["errors"], 0)

    def test_semicolon_delimiter_override(self):
        text = (self.HEADER.replace("\t", ";") + "\n"
                + self.ROW.replace("\t", ";") + "\n")
        report = self.audit_text(text, delimiter="semicolon")
        self.assertEqual(report["summary"]["delimiter"], "semicolon")
        self.assertEqual(report["summary"]["rows"], 1)

    def test_empty_file_exits_2(self):
        with self.assertRaises(mfd.FeedError):
            self.audit_text("")

    def test_header_only_exits_2(self):
        with self.assertRaises(mfd.FeedError):
            self.audit_text(self.HEADER + "\n")

    def test_missing_required_column_named(self):
        header = self.HEADER.replace("\tprice", "")
        row = self.ROW.replace("\t15.00 USD", "")
        with self.assertRaises(mfd.FeedError) as ctx:
            self.audit_text(header + "\n" + row + "\n")
        self.assertIn("price", str(ctx.exception))


class TestReportShape(FeedTestCase):
    def test_coverage_and_price_range_and_availability(self):
        rows = [clean_row(price="10.00 USD"),
                clean_row(price="20.00 USD", availability="out_of_stock"),
                clean_row(price="30.00 USD")]
        report = self.audit_rows(rows)
        coverage = {c["attribute"]: c for c in report["coverage"]}
        self.assertEqual(coverage["gtin"]["percent"], 100.0)
        self.assertEqual(coverage["brand"]["present"], 3)
        price = report["price_ranges"][0]
        self.assertEqual((price["min"], price["median"], price["max"]),
                         (10.0, 20.0, 30.0))
        self.assertEqual(report["availability_split"],
                         {"in_stock": 2, "out_of_stock": 1})

    def test_top_fixes_capped_at_five(self):
        report = mfd.audit_file(str(SAMPLES / "sample.tsv"), today=TODAY)
        self.assertLessEqual(len(report["top_fixes"]), 5)
        counts = [slot["count"] for slot in report["top_fixes"]]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_health_score_formula(self):
        rows = [clean_row(brand=""), clean_row(), clean_row(), clean_row()]
        report = self.audit_rows(rows)
        # 1 error over 4 rows: 100 - 25/4 = 93.75, rounded to 93.8
        self.assertEqual(report["summary"]["health_score"], 93.8)


class TestSampleFiles(unittest.TestCase):
    def run_main(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = mfd.main(argv)
        return code, buffer.getvalue()

    def test_clean_sample_scores_100_and_exits_0(self):
        code, output = self.run_main(
            [str(SAMPLES / "clean.tsv"), "--today", "2026-12-11"])
        self.assertEqual(code, 0)
        self.assertIn("health score   100.0", output)
        report = mfd.audit_file(str(SAMPLES / "clean.tsv"), today=TODAY)
        self.assertEqual(report["summary"]["rows"], 20)

    def test_dirty_sample_exercises_every_error_code(self):
        report = mfd.audit_file(str(SAMPLES / "sample.tsv"), today=TODAY)
        found = {f["code"] for f in report["findings"]
                 if f["severity"] == "error"}
        expected = {code for code, (severity, _) in mfd.CHECK_INFO.items()
                    if severity == "error"}
        self.assertEqual(found, expected)

    def test_dirty_sample_exits_1(self):
        code, _ = self.run_main(
            [str(SAMPLES / "sample.tsv"), "--today", "2026-12-11"])
        self.assertEqual(code, 1)

    def test_warnings_only_exits_0_default_1_strict(self):
        path = str(SAMPLES / "warnings-only.tsv")
        code, _ = self.run_main([path, "--today", "2026-12-11"])
        self.assertEqual(code, 0)
        code, _ = self.run_main([path, "--today", "2026-12-11", "--strict"])
        self.assertEqual(code, 1)
        code, _ = self.run_main(
            [path, "--today", "2026-12-11", "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_fail_on_never_exits_0(self):
        code, _ = self.run_main([str(SAMPLES / "sample.tsv"),
                                 "--today", "2026-12-11",
                                 "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_check_flag_exits_1_on_errors(self):
        code, _ = self.run_main([str(SAMPLES / "sample.tsv"),
                                 "--today", "2026-12-11", "--check"])
        self.assertEqual(code, 1)

    def test_json_format_and_alias(self):
        for argv in ([str(SAMPLES / "clean.tsv"), "--format", "json"],
                     [str(SAMPLES / "clean.tsv"), "--json"]):
            code, output = self.run_main(argv + ["--today", "2026-12-11"])
            self.assertEqual(code, 0)
            payload = json.loads(output)
            self.assertIn("summary", payload)
            self.assertIn("coverage", payload)
            self.assertIn("findings", payload)

    def test_csv_format(self):
        code, output = self.run_main([str(SAMPLES / "sample.tsv"),
                                      "--today", "2026-12-11",
                                      "--format", "csv"])
        self.assertEqual(code, 1)
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertTrue(rows)
        self.assertIn("duplicate_id", [row["code"] for row in rows])

    def test_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.txt"
            code, output = self.run_main([str(SAMPLES / "clean.tsv"),
                                          "--today", "2026-12-11",
                                          "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(output, "")
            self.assertIn("merchant-feed-doctor",
                          out.read_text(encoding="utf-8"))

    def test_missing_file_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = mfd.main(["/nonexistent/feed.tsv"])
        self.assertEqual(code, 2)

    def test_bad_today_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                mfd.main([str(SAMPLES / "clean.tsv"),
                          "--today", "11-12-2026"])
        self.assertEqual(ctx.exception.code, 2)

    def test_max_examples_zero_hides_examples(self):
        code, output = self.run_main([str(SAMPLES / "sample.tsv"),
                                      "--today", "2026-12-11",
                                      "--max-examples", "0"])
        self.assertEqual(code, 1)
        self.assertIn("Example findings (up to 0", output)


if __name__ == "__main__":
    unittest.main()
