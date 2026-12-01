# tests/test_organizer.py
#
# Run with: pytest tests/test_organizer.py -v
#
# Tests are written BEFORE implementation (loop development).
# All tests will FAIL until src/organizer.py is written.
# That is expected and correct.

import pytest
from src.organizer import (
    format_po_number,
    format_date,
    format_vendor_name,
    get_destination_folder,
    generate_filename,
)


class TestFormatPoNumber:
    """
    Rule: split on '-', take the part AFTER the dash,
    strip ALL leading zeros, prepend 'PO000' (always exactly 3 zeros).

    HUNTG-0000052476
        → after dash:     0000052476
        → strip zeros:    52476
        → prepend PO000:  PO00052476
    """

    def test_standard_case(self):
        """Primary real-world example from Rubin's POs."""
        assert format_po_number("HUNTG-0000052476") == "PO00052476"

    def test_smaller_number(self):
        # 0000001234 → 1234 → PO0001234
        assert format_po_number("HUNTG-0000001234") == "PO0001234"

    def test_single_digit_po(self):
        # 0000000001 → 1 → PO0001
        assert format_po_number("HUNTG-0000000001") == "PO0001"

    def test_different_vendor_prefix(self):
        # Prefix before dash should not matter
        assert format_po_number("XYZ-0000052476") == "PO00052476"


class TestFormatDate:
    """
    Input:  US date string from document (M/D/YYYY)
            or ISO date Claude may return (YYYY-MM-DD)
    Output: YYYY.MM.DD with zero-padded month and day

    9/11/2026   → 2026.09.11
    11/30/2026  → 2026.11.30
    """

    def test_single_digit_month_and_day(self):
        assert format_date("9/11/2026") == "2026.09.11"

    def test_double_digit_month_and_day(self):
        assert format_date("11/30/2026") == "2026.11.30"

    def test_single_digit_day(self):
        assert format_date("1/5/2026") == "2026.01.05"

    def test_iso_format_passthrough(self):
        """Claude may extract dates as YYYY-MM-DD — handle both."""
        assert format_date("2026-11-30") == "2026.11.30"


class TestFormatVendorName:
    """
    Replace spaces with underscores. No case changes.

    Motion Industries → Motion_Industries
    Grainger          → Grainger
    """

    def test_two_word_vendor(self):
        assert format_vendor_name("Motion Industries") == "Motion_Industries"

    def test_single_word_vendor(self):
        assert format_vendor_name("Grainger") == "Grainger"

    def test_already_underscored(self):
        assert format_vendor_name("Motion_Industries") == "Motion_Industries"

    def test_cintas(self):
        assert format_vendor_name("Cintas") == "Cintas"

    def test_honey_bee(self):
        assert format_vendor_name("Honey Bee") == "Honey_Bee"

    # --- Domain suffix normalization ---
    def test_strips_dot_com(self):
        assert format_vendor_name("Amazon.com") == "Amazon"

    def test_strips_dot_com_and_capitalizes(self):
        assert format_vendor_name("grainger.com") == "Grainger"

    @pytest.mark.parametrize("name", ["Acme.net", "Acme.org", "Acme.co", "ACME.COM"])
    def test_strips_other_suffixes_case_insensitive(self, name):
        assert format_vendor_name(name).lower() == name.split(".")[0].lower()
        assert "." not in format_vendor_name(name)

    def test_no_tld_only_underscored(self):
        """No TLD to strip: only the usual space -> underscore applies."""
        assert format_vendor_name("Motion Industries") == "Motion_Industries"

    def test_only_trailing_suffix_removed(self):
        assert format_vendor_name("Company.community") == "Company.community"
        assert format_vendor_name("Co Supply") == "Co_Supply"


class TestGetDestinationFolder:
    """
    Maps (doc_type, vendor) → destination folder name string.

    doc_type values:
        "purchase_order"      → PO's
        "packing_slip"        → Packing_Slips_{Vendor}  (or Packing_Slips_Misc)
        "credit_card_receipt" → Credit_Card_Receipts
        "bill_of_lading_in"   → Bill_Of_Lading_In
        "bill_of_lading_out"  → Bill_Of_Lading_Out
    """

    # --- Purchase Orders ---
    def test_purchase_order(self):
        assert get_destination_folder("purchase_order", "Motion Industries") == "PO's"

    def test_purchase_order_vendor_irrelevant(self):
        """Vendor does not change the PO folder."""
        assert get_destination_folder("purchase_order", "Grainger") == "PO's"

    # --- Packing Slips ---
    def test_packing_slip_motion_industries(self):
        assert (
            get_destination_folder("packing_slip", "Motion Industries")
            == "Packing_Slips_Motion_Industries"
        )

    def test_packing_slip_grainger(self):
        assert (
            get_destination_folder("packing_slip", "Grainger")
            == "Packing_Slips_Grainger"
        )

    def test_packing_slip_unknown_vendor(self):
        assert (
            get_destination_folder("packing_slip", None)
            == "Packing_Slips_Misc"
        )

    # --- Credit Card Receipts ---
    def test_credit_card_receipt(self):
        """Vendor is irrelevant — all CC receipts go to same folder."""
        assert (
            get_destination_folder("credit_card_receipt", "Cintas")
            == "Credit_Card_Receipts"
        )

    # --- Bills of Lading ---
    def test_bill_of_lading_in(self):
        assert (
            get_destination_folder("bill_of_lading_in", "Some Vendor")
            == "Bill_Of_Lading_In"
        )

    def test_bill_of_lading_out(self):
        assert (
            get_destination_folder("bill_of_lading_out", "Some Vendor")
            == "Bill_Of_Lading_Out"
        )

    # --- Unknown doc type ---
    def test_unknown_doc_type_raises(self):
        with pytest.raises(ValueError):
            get_destination_folder("invoice", "Grainger")


class TestGenerateFilename:
    """
    Builds the full filename string from extracted document data.

    Format:
        YYYY.MM.DD - Vendor - Description[ - PartNumber][ - PONumber]

    Optional fields (omitted from filename when None):
        part_number  → omitted if consumable (no part number on document)
        po_number    → omitted if no PO (e.g. credit card purchase)
    """

    def test_full_inventory_packing_slip(self):
        """
        PRIMARY REAL-WORLD EXAMPLE.
        Motion Industries packing slip, inventory item.
        Has both part number and PO.

        Expected: 2026.11.30 - Motion Industries - 3V250 Belt - 11637 - PO00052476
        """
        data = {
            "date": "11/30/2026",
            "vendor": "Motion Industries",
            "description": "3V250 Belt",
            "part_number": "11637",
            "po_number": "HUNTG-0000052476",
        }
        expected = "2026.11.30 - Motion Industries - 3V250 Belt - 11637 - PO00052476"
        assert generate_filename(data) == expected

    def test_consumable_with_po_no_part_number(self):
        """
        Grainger consumable: no part number, still has PO.
        Part number segment is omitted entirely.
        """
        data = {
            "date": "11/30/2026",
            "vendor": "Grainger",
            "description": "Safety Gloves",
            "part_number": None,
            "po_number": "HUNTG-0000012345",
        }
        expected = "2026.11.30 - Grainger - Safety Gloves - PO00012345"
        assert generate_filename(data) == expected

    def test_credit_card_receipt_no_po_no_part(self):
        """
        Credit card receipt: no PO, no part number.
        Shortest filename form.
        """
        data = {
            "date": "11/15/2026",
            "vendor": "Cintas",
            "description": "Uniforms",
            "part_number": None,
            "po_number": None,
        }
        expected = "2026.11.15 - Cintas - Uniforms"
        assert generate_filename(data) == expected

    def test_inventory_part_no_po(self):
        """
        Edge case: has part number but no PO
        (e.g. ordered on credit card instead of PO).
        """
        data = {
            "date": "11/01/2026",
            "vendor": "Motion Industries",
            "description": "Bearing Flange",
            "part_number": "7072",
            "po_number": None,
        }
        expected = "2026.11.01 - Motion Industries - Bearing Flange - 7072"
        assert generate_filename(data) == expected

    def test_requested_by_appended_last(self):
        """requested_by is the final segment, after part number and PO."""
        data = {
            "date": "11/30/2026",
            "vendor": "Motion Industries",
            "description": "3V250 Belt",
            "part_number": "11637",
            "po_number": "HUNTG-0000052476",
            "requested_by": "Bob",
        }
        result = generate_filename(data)
        assert result.endswith(" - For Bob")
        assert result == (
            "2026.11.30 - Motion Industries - 3V250 Belt - 11637 - PO00052476 - For Bob"
        )

    def test_requested_by_with_minimal_fields(self):
        data = {
            "date": "11/15/2026",
            "vendor": "Cintas",
            "description": "Uniforms",
            "part_number": None,
            "po_number": None,
            "requested_by": "Bob",
        }
        assert generate_filename(data) == "2026.11.15 - Cintas - Uniforms - For Bob"

    @pytest.mark.parametrize("value", [None, ""])
    def test_requested_by_absent_is_unchanged(self, value):
        data = {
            "date": "11/30/2026",
            "vendor": "Grainger",
            "description": "Safety Gloves",
            "part_number": None,
            "po_number": "HUNTG-0000012345",
            "requested_by": value,
        }
        assert generate_filename(data) == "2026.11.30 - Grainger - Safety Gloves - PO00012345"
