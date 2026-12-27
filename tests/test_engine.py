import datetime as dt
import math

import pytest

from villa_landscape import cadbridge, climate, finishes, geo, irrigation as irr, mep, pricing, project

USES = dict(front="paving_stone", back="lawn", left="planting", right="planting")


def villa(**kw):
    a = dict(name="Villa", site_w=20, site_d=30, setbacks=dict(front=5, back=8, left=2, right=2), floors=2, rooms=[], uses=USES, zones=[],
             trees=8, lights=12, eto=10.0, eto_source="test", source=(0.5, 0.5), settings={}) | kw
    return project.build(**a)


def test_fao56_example_18():
    # FAO-56 example 18 (Brussels, 6 July): 3.9 mm/day
    assert climate.fao56_eto(21.5, 12.3, None, 2.078, 22.07, 50.8, 187, 100, ea=1.409) == pytest.approx(3.88, abs=.03)


def test_power_payload_parsing_skips_missing():
    days = [(dt.date(2024, 1, 1) + dt.timedelta(i)).strftime("%Y%m%d") for i in range(366)]
    vals = dict(T2M_MAX=40, T2M_MIN=25, RH2M=20, WS2M=3, ALLSKY_SFC_SW_DWN=25)
    par = {k: {d: v for d in days} for k, v in vals.items()}
    par["RH2M"]["20240701"] = -999
    m = climate.monthly_eto({"properties": {"parameter": par}, "geometry": {"coordinates": [46.7, 24.7, 600]}}, 24.7)
    assert len(m) == 12 and all(3 < v < 20 for v in m.values())


def test_hazen_williams_hand_calc():
    # Q 10 m3/h, D 66 mm, L 100 m, C 145, written out independently
    q, d = 10 / 3600, .066
    assert irr.hw_loss(10, 66, 100) == pytest.approx(10.67 * 100 * (q / 145) ** 1.852 * d ** -4.87)
    assert irr.christiansen(12) == pytest.approx(.3934, abs=.002)


def test_areas_balance():
    p = villa()
    assert p["building"]["area_m2"] == 16 * 17
    assert sum(z["area_m2"] for z in p["zones"]) + p["building"]["area_m2"] == pytest.approx(600)
    assert sum(p["trees"].values()) == 8


def test_head_flows_equal_precip_times_area():
    p = villa(trees=0)
    lawn = next(z for z in p["zones"] if z["type"] == "lawn")
    q = sum(v["flow_m3h"] for v in p["irrigation"]["valves"] if v["kind"] in ("spray", "rotor"))
    assert q == pytest.approx(40 * lawn["area_m2"] / 1000, rel=.001)


def test_network_is_a_tree_and_avoids_building():
    p = villa()
    b, mains = p["building"], p["irrigation"]["mains"]
    ends = [tuple(m["end"]) for m in mains]
    assert len(ends) == len(set(ends))
    for m in mains:
        for t in (.1, .5, .9):
            x = m["start"][0] + t * (m["end"][0] - m["start"][0]); y = m["start"][1] + t * (m["end"][1] - m["start"][1])
            assert not (b["x"] + .01 < x < b["x"] + b["w"] - .01 and b["y"] + .01 < y < b["y"] + b["h"] - .01)
        assert m["velocity_ms"] <= 1.5
    assert {tuple(v["at"]) for v in p["irrigation"]["valves"]} <= set(ends) | {(0.5, 0.5)}


def test_demand_matches_water_balance():
    p = villa(trees=0)
    a = {t: sum(z["area_m2"] for z in p["zones"] if z["type"] == t) for t in ("lawn", "planting")}
    expect = (10 * .8 / .7 * a["lawn"] + 10 * .5 / .9 * a["planting"]) / 1000
    assert p["irrigation"]["peak_daily_demand_m3"] == pytest.approx(expect, rel=.01)


def test_shifts_fit_window_and_valve_limit():
    p = villa(site_w=120, site_d=90, setbacks=None, trees=60, settings={"watering_window_h": 4})
    i = p["irrigation"]
    assert i["daily_runtime_h"] <= 4
    assert all(v["flow_m3h"] <= 5.001 for v in i["valves"])
    assert sorted(x for s in i["shifts"] for x in s) == sorted(v["id"] for v in i["valves"])


def test_room_blocking_keeps_areas():
    r = [dict(name="Majlis", area=40, floor=0, kind='living'), dict(name="Living", area=60, floor=0, kind='living'), dict(name="Kitchen", area=25, floor=0, kind='living')]
    p = villa(rooms=r)
    got = {x["name"]: x["area_m2"] for x in p["rooms"]}
    assert got["Majlis"] == pytest.approx(40, abs=.02) and sum(got.values()) == pytest.approx(272, abs=.05)


@pytest.mark.parametrize("kw,msg", [
    (dict(rooms=[dict(name="Hall", area=999, floor=0, kind='living')]), "footprint"),
    (dict(zones=[dict(name="Z", type="lawn", x=5, y=6, w=5, h=5)]), "overlaps"),
    (dict(setbacks=dict(front=20, back=10, left=2, right=2)), "Setbacks"),
    (dict(source=(10, 15)), "inside the building")])
def test_bad_input_is_explained(kw, msg):
    with pytest.raises(ValueError, match=msg):
        villa(**kw)


def test_pricing_arithmetic_and_vat():
    sa = pricing.get_country("السعودية")
    r = pricing.price([dict(code="TURF_NATURAL", qty=100)], sa, pricing.load_rates(sa))
    assert (r["subtotal_low"], r["subtotal_high"]) == (2500, 4500)
    assert (r["total_low"], r["total_high"]) == (2875, 5175) and r["complete"]


def test_missing_rate_is_reported_not_zero():
    qa = pricing.get_country("QA")
    r = pricing.price([dict(code="TURF_NATURAL", qty=100)], qa, pricing.load_rates(qa))
    assert r["unpriced"] == ["TURF_NATURAL"] and not r["complete"] and r["lines"][0]["amount_low"] is None


def test_irrigation_never_counted_twice():
    sa = pricing.get_country("SA")
    items = [dict(code="IRR_DRIP_SYSTEM", qty=10), dict(code="IRR_VALVE", qty=1)]
    rates = pricing.load_rates(sa) | {"IRR_VALVE": dict(low=100, high=100, kind="cost", source="q", checked="2026-12-01", origin="private file")}
    d = pricing.price(items, sa, rates, None, 26, today=dt.date(2026, 12, 25))
    assert d["basis"]["irrigation"] == "detailed" and d["subtotal_low"] == 126
    assert pricing.price(items, sa, rates, {"irrigation": "elemental"})["subtotal_low"] == 200


def test_private_csv_overrides(tmp_path):
    f = tmp_path / "r.csv"
    f.write_text("code,low,high,kind\nTURF_NATURAL,30,,sell\n", "utf-8")
    sa = pricing.get_country("SA")
    assert pricing.load_rates(sa, str(f))["TURF_NATURAL"]["high"] == 30
    f.write_text("code,low\nNOPE,1\n", "utf-8")
    with pytest.raises(ValueError, match="unknown code"):
        pricing.load_rates(sa, str(f))


def test_packs_are_sound():
    from villa_landscape.catalogue import ITEMS
    for p in pricing.countries().values():
        for r in p["rates"]:
            assert r["code"] in ITEMS and 0 < r["low"] <= r["high"] and r["source"] and dt.date.fromisoformat(r["checked"])


def test_auto_programme_builds_villa_and_palace():
    v = villa()
    assert {"majlis", "kitchen", "master", "bathroom"} <= {r["kind"] for r in v["rooms"]}
    big = villa(site_w=60, site_d=60, setbacks=dict(front=15, back=15, left=10, right=10), floors=3, bedrooms=10, grade="luxury")
    assert "cinema" in {r["kind"] for r in big["rooms"]}
    assert {i["code"] for i in big["boq"]} >= {"BUILDING_LUXURY", "MARBLE", "AC_DUCTED_TR"}


def test_cooling_hand_calc():
    b = dict(x=0, y=0, w=10, h=10, floors=2, area_m2=100, built_up_area_m2=200)
    r = dict(name="Bed", kind="bedroom", floor=1, x=0, y=0, w=5, h=4, area_m2=20)
    st = mep.DEFAULTS
    # Corner room, top floor: 9 m of outside wall x 3.2 m, 15% glass, 22 K difference
    wall, win = 28.8 * .85, 28.8 * .15
    w = wall * .342 * 30 + 20 * .202 * 47 + win * (2.668 * 22 + .25 * 550) + 2 * 130 + 20 * 8 + 150 + (2 * 3.5 + 20 * .3) * (1.2 * 22 + 15)
    assert mep.cooling([r], b, st)[0]["load_w"] == pytest.approx(w * 1.1, abs=1)


def test_cables_protect_and_limit_voltage_drop():
    p = villa()
    st, e = p["mep"]["settings"], p["mep"]["electrical"]
    for c in e["circuits"]:
        three = c["phases"] == 3
        assert c["amps"] <= c["breaker_a"] <= mep._iz(c["wire_mm2"], three, st)
        assert c["vd_pct"] <= st["vd_final_pct"]
    for f in e["feeders"]:
        assert f["amps"] <= f["breaker_a"] <= f["runs"] * mep._iz(f["mm2"], True, st) and f["vd_pct"] <= st["vd_feeder_pct"]
    assert max(e["phase_kw"]) - min(e["phase_kw"]) < .15 * sum(e["phase_kw"])
    assert e["demand_kw"] < e["connected_kw"]


def test_voltage_drop_hand_calc():
    # 20 A, 30 m, 4 mm2, single phase: 2 x 20 x 30 x (4.61 x 1.2 x .9 + .08 x .436)/1000 = 6.02 V = 2.62%
    assert mep.pick_cable(20, 20, 30, False, 3, mep.DEFAULTS)[::2] == (4, pytest.approx(2.62, abs=.01))


def test_finish_areas_match_rooms():
    p = villa(materials=dict(floor_main="marble", floor_bedrooms="parquet", wet_areas="ceramic"))
    q = {i["code"]: i["qty"] for i in p["boq"]}
    main = sum(r["area_m2"] for r in p["rooms"] if r["kind"] in finishes.MAIN)
    assert q["MARBLE"] == pytest.approx(main, abs=.1)
    assert q["GYPSUM_FLAT"] == pytest.approx(544, abs=.5)
    with pytest.raises(ValueError, match="not an option"):
        villa(materials=dict(doors="gold"))


def test_building_never_counted_twice():
    sa = pricing.get_country("SA")
    p = villa()
    r = pricing.price(p["boq"], sa, pricing.load_rates(sa))
    assert r["basis"]["building"] == "elemental"
    by = {l["code"]: l for l in r["lines"]}
    assert by["BUILDING_VILLA"]["amount_low"] == 544 * 4100 and by["SHELL"]["status"] == "included elsewhere"
    d = pricing.price(p["boq"], sa, pricing.load_rates(sa), {"building": "detailed"})
    by = {l["code"]: l for l in d["lines"]}
    assert by["BUILDING_VILLA"]["status"] == "included elsewhere" and by["SHELL"]["amount_low"] == 544 * 500


def test_vat_inclusive_shop_price_is_not_taxed_twice():
    sa = pricing.get_country("SA")
    r = pricing.price([dict(code="AC_SPLIT_24", qty=1)], sa, pricing.load_rates(sa))
    assert r["total_low"] == pytest.approx(2053, abs=.02)


@pytest.mark.parametrize("link,want", [
    ("https://www.google.com/maps/place/X/@24.7,46.6,17z/data=!3d24.7136!4d46.6753", (24.7136, 46.6753)),
    ("https://www.google.com/maps?q=26.42,50.08", (26.42, 50.08)), ("26.4207, 50.0888", (26.4207, 50.0888))])
def test_map_links(link, want):
    assert geo.parse_link(link) == want


def test_short_link_is_explained():
    with pytest.raises(ValueError, match="Short links"):
        geo.parse_link("https://maps.app.goo.gl/abc")


@pytest.mark.parametrize("bearing", [0, 37, 90, 250])
def test_map_keeps_size_and_direction(bearing):
    f = geo.projector(dict(w=20, h=30), 26.42, 50.09, bearing)
    (x0, y0), (x1, y1), (x2, y2) = f(0, 0), f(0, 30), f(20, 0)
    k = 6371008.8 * math.pi / 180
    n, e = (y1 - y0) * k, (x1 - x0) * k * math.cos(math.radians(26.42))
    assert math.hypot(n, e) == pytest.approx(30, abs=.01) and math.degrees(math.atan2(e, n)) % 360 == pytest.approx(bearing, abs=.05)
    n, e = (y2 - y0) * k, (x2 - x0) * k * math.cos(math.radians(26.42))
    assert math.hypot(n, e) == pytest.approx(20, abs=.01) and math.degrees(math.atan2(e, n)) % 360 == pytest.approx((bearing + 90) % 360, abs=.05)


def test_kmz_is_valid_xml(tmp_path):
    import xml.etree.ElementTree as ET
    import zipfile
    geo.write_kmz(villa(name="A & B <test>"), tmp_path / "m.kmz", 26.42, 50.09, 0, "map")
    root = ET.fromstring(zipfile.ZipFile(tmp_path / "m.kmz").read("doc.kml"))
    assert len(root.findall(".//{*}Polygon")) == 6 and len(root.findall(".//{*}LineString")) > 0


def test_cad_scripts():
    p = villa()
    import ast
    ast.parse(cadbridge.revit(p, 3.2)); ast.parse(cadbridge.autocad("C:\\x\\plan.dxf"))
    # Outer walls appear once, full length
    s = cadbridge._segments([r for r in p["rooms"] if r["floor"] == 0])
    assert [2, 5, 18, 5] in s and len({tuple(x) for x in s}) == len(s)


def test_custom_block_library(tmp_path, monkeypatch):
    import ezdxf
    from villa_landscape import outputs
    lib = ezdxf.new(); lib.header["$INSUNITS"] = 4
    lib.blocks.new("VL_TREE").add_circle((0, 0), 1000)
    lib.saveas(tmp_path / "lib.dxf")
    monkeypatch.setenv("VILLA_MCP_BLOCKS", str(tmp_path / "lib.dxf"))
    outputs.write_dxf(villa(), tmp_path / "p.dxf")
    d = ezdxf.readfile(tmp_path / "p.dxf")
    assert d.blocks["VL_TREE"][0].dxf.radius == 1000
    assert next(i for i in d.modelspace().query("INSERT") if i.dxf.name == "VL_TREE").dxf.xscale == pytest.approx(.0015)
    assert not d.audit().has_errors


def test_trees_stay_clear_of_the_building():
    p = villa()
    b, r = p["building"], irr.DEFAULTS["tree_canopy_m"] / 2
    for v in p["irrigation"]["valves"]:
        for x, y, _ in v["heads"] if v["kind"] == "bubbler" else []:
            assert not (b["x"] - r < x < b["x"] + b["w"] + r and b["y"] - r < y < b["y"] + b["h"] + r)


def test_block_library_is_complete(tmp_path):
    import ezdxf

    from villa_landscape import library
    names = library.write(tmp_path / "b.dxf")
    d = ezdxf.readfile(tmp_path / "b.dxf")
    assert not d.audit().errors and all(len(d.blocks[n]) for n in names)
    assert all(p["block"] in names for p in library.PRODUCTS["products"])
