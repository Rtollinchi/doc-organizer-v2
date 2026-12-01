"""CLI pipeline: extract -> confirm each field -> rename + move into Documents/.

Usage: python main.py path/to/scan.pdf
"""
import json
import os
import shutil
import sys

from src.catalog import lookup_part, save_part
from src.organizer import format_date, format_po_number, generate_filename, get_destination_folder

# Root folder the documents are filed under. Override with DOC_ORGANIZER_ROOT.
DOCUMENTS_DIR = os.environ.get(
    "DOC_ORGANIZER_ROOT",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "Documents"),
)

DOC_TYPES = [
    "purchase_order",
    "packing_slip",
    "credit_card_receipt",
    "bill_of_lading_in",
    "bill_of_lading_out",
]


def ask(label, default=None):
    """Show a field with its extracted value. Enter keeps it; typing replaces it."""
    shown = default if default else "(none)"
    answer = input(f"{label} [{shown}]: ").strip()
    return answer or default


def ask_yes_no(question, default=True):
    suffix = "[Y/n]" if default else "[y/N]"
    answer = input(f"{question} {suffix}: ").strip().lower()
    if not answer:
        return default
    return answer.startswith("y")


def confirm_date(extracted):
    while True:
        value = ask("Date", extracted)
        try:
            format_date(value)
            return value
        except (ValueError, AttributeError):
            print("  Could not read that date. Use M/D/YYYY or YYYY-MM-DD.")


def confirm_required(label, extracted):
    while True:
        value = ask(label, extracted)
        if value:
            return value
        print(f"  {label} is required.")


def confirm_doc_type(extracted):
    print("Document type:")
    for i, doc_type in enumerate(DOC_TYPES, 1):
        print(f"  {i}. {doc_type}")
    default = DOC_TYPES.index(extracted) + 1 if extracted in DOC_TYPES else None
    while True:
        prompt = f"Pick 1-{len(DOC_TYPES)}" + (f" [{default}]" if default else "") + ": "
        answer = input(prompt).strip()
        if not answer and default:
            return DOC_TYPES[default - 1]
        if answer.isdigit() and 1 <= int(answer) <= len(DOC_TYPES):
            return DOC_TYPES[int(answer) - 1]
        print("  Invalid choice.")


def confirm_part(extracted_part, description):
    """
    Returns (part_number, description, new_catalog_entry).
    Blank part number = consumable. new_catalog_entry is (part, description) or None;
    it is only saved to the catalog after the final confirmation.
    """
    print("Part number (leave blank for a consumable; type - to clear the extracted value)")
    answer = input(f"Part number [{extracted_part or '(none)'}]: ").strip()
    part = extracted_part if not answer else ("" if answer == "-" else answer)
    if not part:
        return None, description, None

    stored = lookup_part(part)
    if stored:
        print(f"  Catalog has {part} as: {stored}")
        if ask_yes_no("  Use this description?"):
            return part, stored, None
        new_desc = confirm_required("  New description", description)
        return part, new_desc, (part, new_desc)

    print(f"  {part} is not in the catalog yet.")
    new_desc = confirm_required("  Description for this part", description)
    return part, new_desc, (part, new_desc)


MAX_DESCRIPTION_LEN = 40


def validate_description(description):
    """Soft warning: show it once, then accept a shorter version or Enter to keep as-is."""
    if len(description) > MAX_DESCRIPTION_LEN:
        print(f"  Warning: description is {len(description)} characters (recommended max {MAX_DESCRIPTION_LEN}).")
        shorter = input(f"  Shorten it, or press Enter to keep [{description}]: ").strip()
        if shorter:
            description = shorter
    return description


def validate_part(part_number):
    while part_number and "," in part_number:
        print("  Warning: only one part number is supported, but this contains a comma.")
        answer = input(f"  Pick one from [{part_number}], or type - to clear: ").strip()
        if answer == "-":
            part_number = None
        elif answer:
            part_number = answer
    return part_number


def confirm_po(extracted):
    while True:
        raw = ask("PO number (blank/none if no PO)", extracted)
        if not raw:
            return None
        try:
            print(f"  Formatted: {format_po_number(raw)}")
            return raw
        except IndexError:
            print("  Expected a format like HUNTG-0000052476.")


def safe_filename(name):
    return name.replace("/", "-").replace("\\", "-")


def main(argv):
    if len(argv) != 2:
        print("Usage: python main.py <file_path>")
        return 1
    file_path = argv[1]
    if not os.path.isfile(file_path):
        print(f"File not found: {file_path}")
        return 1

    from src.extractor import extract_data  # imported here so helpers stay importable without API deps

    print(f"Extracting data from {file_path} ...")
    try:
        extracted = json.loads(extract_data(file_path))
    except Exception as e:
        print(f"Extraction failed: {e}")
        return 1

    print("\nConfirm each field (Enter keeps the extracted value).\n")
    date = confirm_date(extracted.get("date"))
    vendor = confirm_required("Vendor", extracted.get("vendor"))
    doc_type = confirm_doc_type(extracted.get("doc_type"))
    description = confirm_required("Description", extracted.get("description"))
    requested_by = input("Requested by (press Enter to skip): ").strip() or None
    part_number, description, new_entry = confirm_part(extracted.get("part_number"), description)
    po_number = confirm_po(extracted.get("purchase_order_number"))

    # Validate before building the filename.
    description = validate_description(description)
    part_number = validate_part(part_number)
    # Recompute the catalog entry now that part/description are final.
    new_entry = (part_number, description) if part_number and lookup_part(part_number) != description else None

    data = {
        "date": date,
        "vendor": vendor,
        "description": description,
        "part_number": part_number,
        "po_number": po_number,
        "requested_by": requested_by,
    }
    ext = os.path.splitext(file_path)[1]
    filename = safe_filename(generate_filename(data)) + ext
    folder = get_destination_folder(doc_type, vendor)
    dest_dir = os.path.join(DOCUMENTS_DIR, folder)
    dest_path = os.path.join(dest_dir, filename)

    print("\nProposed:")
    print(f"  Filename: {filename}")
    print(f"  Folder:   {dest_dir}")
    if not ask_yes_no("Rename and move?"):
        print("Cancelled. Nothing changed.")
        return 0

    if os.path.exists(dest_path):
        print(f"A file already exists at {dest_path}. Nothing changed.")
        return 1

    os.makedirs(dest_dir, exist_ok=True)
    shutil.move(file_path, dest_path)
    if new_entry:
        save_part(*new_entry)
        print(f"Saved {new_entry[0]} to the parts catalog.")
    print(f"Done: {dest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
