import os
import re
import json
import shutil


def format_po_number(po_number):
    """HUNTG-0000052476 -> PO00052476"""
    after_dash = po_number.split("-", 1)[1]
    return "PO000" + after_dash.lstrip("0")


def format_date(date_str):
    """M/D/YYYY or YYYY-MM-DD -> YYYY.MM.DD"""
    if "-" in date_str:
        year, month, day = date_str.split("-")
    else:
        month, day, year = date_str.split("/")
    return f"{int(year):04d}.{int(month):02d}.{int(day):02d}"


def format_vendor_name(vendor):
    """
    Normalize a vendor name for use in folder names.

    Strips a trailing .com/.net/.org/.co (case-insensitive), capitalizes the
    first letter, and replaces spaces with underscores.
    Amazon.com -> Amazon, grainger.com -> Grainger, Motion Industries -> Motion_Industries
    """
    name = re.sub(r"\.(com|net|org|co)$", "", vendor.strip(), flags=re.IGNORECASE)
    name = name.replace(" ", "_")
    return name[:1].upper() + name[1:]


def get_destination_folder(doc_type, vendor):
    """Map (doc_type, vendor) -> destination folder name."""
    if doc_type == "purchase_order":
        return "PO's"
    if doc_type == "packing_slip":
        if vendor:
            return f"Packing_Slips_{format_vendor_name(vendor)}"
        return "Packing_Slips_Misc"
    if doc_type == "credit_card_receipt":
        return "Credit_Card_Receipts"
    if doc_type == "bill_of_lading_in":
        return "Bill_Of_Lading_In"
    if doc_type == "bill_of_lading_out":
        return "Bill_Of_Lading_Out"
    raise ValueError(f"Unknown doc_type: {doc_type}")


def generate_filename(data):
    """
    YYYY.MM.DD - Vendor - Description[ - PartNumber][ - PONumber][ - For Name]
    """
    parts = [
        format_date(data["date"]),
        data["vendor"],
        data["description"],
    ]
    if data.get("part_number"):
        parts.append(data["part_number"])
    if data.get("po_number"):
        parts.append(format_po_number(data["po_number"]))
    if data.get("requested_by"):
        parts.append(f"For {data['requested_by']}")
    return " - ".join(parts)


if __name__ == "__main__":
    from extractor import extract_data
    result = extract_data("samples/sample.pdf")
    filename = generate_filename(json.loads(result))
    print(filename)
