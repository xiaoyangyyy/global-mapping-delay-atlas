"""Cross-check the published CSV extracts without accessing the raw inputs."""

import csv
import json
from collections import Counter
from pathlib import Path


DATA = Path(__file__).resolve().parent / "data"
YEARS = set(range(2007, 2027))


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def check():
    report = json.loads((DATA / "VERIFIED.json").read_text())
    total = report["grids"]
    annual = {int(r["calendar_year"]): r for r in rows("global_annual.csv")}
    assert set(annual) == YEARS
    assert sum(int(r["grid_count"]) for r in rows("baseline/cohorts.csv")) == total
    inventory = list(rows("panel_inventory.csv"))
    assert len(inventory) == len({r["file"] for r in inventory}) == report["panel_parts"]
    assert sum(int(r["rows"]) for r in inventory) == report["rows"] == len(YEARS) * total
    for year, record in annual.items():
        parts = [r for r in inventory if int(r["year"]) == year]
        assert sum(int(r["rows"]) for r in parts) == int(record["rows"]) == total
        assert bool(int(record["ntl_dn"])) == (year <= 2024)
        assert bool(int(record["isa_new_px"])) == (year <= 2021)

    for key in ("country_id", "city_id"):
        groups = set()
        sums = Counter()
        for r in rows(f"{key}_annual.csv"):
            year = int(r["calendar_year"])
            pair = year, r[key]
            assert year in YEARS and pair not in groups
            groups.add(pair)
            for field in ("grids", "osm_added", "isa_added", "ever_osm", "lit_valid"):
                sums[year, field] += int(float(r[field] or 0))
        for (year, field), value in sums.items():
            assert value == int(float(annual[year][field] or 0)), (key, year, field)
        print(key, len(groups), "annual records verified")

    grids = {r["grid_id"]: r for r in rows("Lagos-grid.csv")}
    assert len(grids) == 4
    expected = {(gid, y) for gid in grids for y in YEARS}
    for r in rows("Lagos-panel-2007-2026.csv"):
        gid, year = r["grid_id"], int(r["calendar_year"])
        expected.remove((gid, year))
        grid = grids[gid]
        assert r["osm_new_ways"] == grid[f"osm_new_{year}"]
        assert r["isa_new_px"] == grid.get(f"isa_new_{year}", "")
        assert bool(r["ntl_dn"]) == (year <= 2024)
        assert r["ever_osm"] == str(bool(grid["osm_year"]) and year >= int(grid["osm_year"]))
    assert not expected
    print("Verified 4 grids, 80 sample rows and", len(inventory), "inventory records")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so assertions are enabled")
    check()
