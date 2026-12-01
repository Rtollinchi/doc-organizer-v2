import json
import os

CATALOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "parts_catalog.json",
)


def load_catalog():
    """Return the parts catalog as a dict ({} if the file doesn't exist)."""
    if not os.path.exists(CATALOG_PATH):
        return {}
    with open(CATALOG_PATH, "r") as f:
        return json.load(f)


def lookup_part(part_number):
    """Return the stored short description, or None if not found."""
    return load_catalog().get(part_number)


def save_part(part_number, description):
    """Save part_number -> description, preserving existing entries."""
    catalog = load_catalog()
    catalog[part_number] = description
    with open(CATALOG_PATH, "w") as f:
        json.dump(catalog, f, indent=2)
