"""scripts/records.py table-readiness logic, with the city's data portal mocked (no network).

Dec. 2, 2026: the building-permits table sits empty on the portal; an empty permits table must be reported as
"skipped" while the liquor-license and MPROP sections still run.
"""
import io
import json
import sys
import urllib.error

import pytest

from conftest import load_script

FULL = {"result": {"total": 1000, "fields": [{"id": "_id"}, {"id": "A"}, {"id": "B"}]}}
EMPTY = {"result": {"total": 0, "fields": [{"id": "_id"}]}}

LIQUOR_ROW = {"TRADE_NAME": "BRAND NEW TAVERN", "CORP_NAME": "BRAND NEW TAVERN LLC", "HOUSE_NR": "2200", "SDIR": "S",
              "STREET": "KINNICKINNIC", "STTYPE": "AV", "LIC_TYPE": "Class B", "EFF_DATE": "2026-12-01"}
SALE_ROW = {"TAXKEY": "1", "HOUSE_NR_LO": "2400", "HOUSE_NR_HI": "2400", "SDIR": "S", "STREET": "KINNICKINNIC", "STTYPE": "AV",
            "CONVEY_DATE": "2026-11-20T00:00:00", "CONVEY_TYPE": "WD", "CONVEY_FEE": "3000", "C_A_CLASS": "2", "NR_UNITS": "0",
            "LAND_USE_GP": "", "OWNER_NAME_1": "KK HOLDINGS LLC", "C_A_TOTAL": "800000"}


@pytest.fixture
def records(monkeypatch):
    mod = load_script("records")
    state = {"tables": {mod.LIQUOR: FULL, mod.MPROP: FULL, mod.PERMITS: EMPTY}, "urls": []}

    def fake_get_json(url, tries=2):
        state["urls"].append(url)
        if "webapi.legistar.com" in url:
            return []
        if "datastore_search?resource_id=" in url:
            rid = url.split("resource_id=")[1].split("&")[0]
            t = state["tables"][rid]
            if isinstance(t, Exception):
                raise t
            return t
        if "datastore_search_sql" in url:
            if mod.LIQUOR in url:
                return {"result": {"records": [LIQUOR_ROW]}}
            if mod.MPROP in url:
                return {"result": {"records": [SALE_ROW]}}
            raise AssertionError("permits were queried although the table is empty")
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr(mod, "get_json", fake_get_json)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    mod.state = state
    return mod


def run_main(mod, tmp_path, monkeypatch, *extra):
    out = tmp_path / "data.json"
    monkeypatch.setattr(sys, "argv", ["records.py", "--tries", "2", "--pause", "0", "--json", str(out), *extra])
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    mod.main()
    return json.loads(out.read_text()), buf.getvalue()


def test_table_ready(records):
    assert records.table_ready(records.LIQUOR) is True
    with pytest.raises(records.Reloading):
        records.table_ready(records.PERMITS)


def test_http_409_means_reloading(records):
    records.state["tables"][records.LIQUOR] = urllib.error.HTTPError("u", 409, "Conflict", {}, None)
    with pytest.raises(records.Reloading):
        records.table_ready(records.LIQUOR)


def test_empty_permits_skipped_liquor_and_sales_proceed(records, tmp_path, monkeypatch):
    data, text = run_main(records, tmp_path, monkeypatch)
    assert [x["name"] for x in data["liquor"]] == ["Brand New Tavern"]
    assert data["liquor"][0]["in_directory"] is False
    assert len(data["sales"]) == 1 and data["sales"][0]["buyer"] == "Kk Holdings Llc"
    assert data["sales"][0]["est_price"] == 1_000_000
    assert data["permits"] == []
    assert "permits: the city's building-permits table is empty on the portal; skipped" in text
    assert "still reloading" not in text
    # the permits table is checked once, not on every retry
    checks = [u for u in records.state["urls"] if f"resource_id={records.PERMITS}" in u]
    assert len(checks) == 1


def test_liquor_reloading_does_not_block_sales(records, tmp_path, monkeypatch):
    records.state["tables"][records.LIQUOR] = EMPTY
    data, text = run_main(records, tmp_path, monkeypatch)
    assert data["liquor"] == []
    assert "liquor: city data portal still reloading" in text
    assert len(data["sales"]) == 1
    liquor_checks = [u for u in records.state["urls"] if f"resource_id={records.LIQUOR}" in u]
    assert len(liquor_checks) == 2  # retried --tries times


def test_report_never_names_private_buyers(records, tmp_path, monkeypatch):
    row = dict(SALE_ROW, OWNER_NAME_1="JANE Q PUBLIC", C_A_CLASS="1", NR_UNITS="6")
    orig = records.get_json

    def with_private(url, tries=2):
        if "datastore_search_sql" in url and records.MPROP in url:
            return {"result": {"records": [row]}}
        return orig(url, tries)
    monkeypatch.setattr(records, "get_json", with_private)
    data, text = run_main(records, tmp_path, monkeypatch)
    assert data["sales"][0]["buyer"] == "(private owner, not shown)"
    assert "Jane" not in text and "JANE" not in text
