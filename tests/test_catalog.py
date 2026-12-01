import json

import pytest

from src import catalog
from src.catalog import load_catalog, lookup_part, save_part


@pytest.fixture(autouse=True)
def temp_catalog(tmp_path, monkeypatch):
    """Point the catalog at a temp file so tests never touch the real one."""
    path = tmp_path / "parts_catalog.json"
    monkeypatch.setattr(catalog, "CATALOG_PATH", str(path))
    return path


class TestLoadCatalog:
    def test_missing_file_returns_empty_dict(self):
        assert load_catalog() == {}

    def test_loads_existing_entries(self, temp_catalog):
        temp_catalog.write_text(json.dumps({"11637": "3V250 Belt"}))
        assert load_catalog() == {"11637": "3V250 Belt"}


class TestLookupPart:
    def test_found(self, temp_catalog):
        temp_catalog.write_text(json.dumps({"11637": "3V250 Belt"}))
        assert lookup_part("11637") == "3V250 Belt"

    def test_not_found_returns_none(self, temp_catalog):
        temp_catalog.write_text(json.dumps({"11637": "3V250 Belt"}))
        assert lookup_part("99999") is None

    def test_missing_file_returns_none(self):
        assert lookup_part("11637") is None


class TestSavePart:
    def test_creates_file_if_missing(self, temp_catalog):
        save_part("7072", "Bearing Flange")
        assert json.loads(temp_catalog.read_text()) == {"7072": "Bearing Flange"}

    def test_preserves_existing_entries(self, temp_catalog):
        temp_catalog.write_text(json.dumps({"11637": "3V250 Belt"}))
        save_part("7072", "Bearing Flange")
        assert load_catalog() == {
            "11637": "3V250 Belt",
            "7072": "Bearing Flange",
        }

    def test_overwrites_same_part(self):
        save_part("7072", "Old")
        save_part("7072", "New")
        assert lookup_part("7072") == "New"
