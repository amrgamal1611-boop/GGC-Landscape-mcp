"""Combine geometry and irrigation into one project with a BOQ."""
from . import finishes, irrigation, layout, mep
from .catalogue import ITEMS
from .program import auto_rooms


def build(name, site_w, site_d, setbacks, floors, rooms, uses, zones, trees, lights, eto, eto_source, source, settings,
          bedrooms=4, grade="standard", materials=None, mep_settings=None):
    site, b, zs = layout.building_and_zones(site_w, site_d, setbacks, uses, zones)
    warnings, room_rects = [], []
    chosen = finishes.resolve(grade, materials or {})
    if rooms and not b:
        raise ValueError("Rooms need a building; provide setbacks")
    if b:
        rooms = rooms or auto_rooms(b.area, floors, bedrooms)
        keys = [(r["name"], r["floor"]) for r in rooms]
        if len(keys) != len(set(keys)):
            raise ValueError("Room names must be unique on each floor")
        if max(r["floor"] for r in rooms) >= floors:
            raise ValueError(f"Room floors run from 0 to {floors - 1}")
        room_rects, w = layout.block_rooms(b, rooms)
        warnings += w
    unused = site.area - (b.area if b else 0) - sum(z.area for z in zs)
    if unused > .5:
        warnings.append(f"{unused:.1f} m2 of the site has no assigned use and is not in the BOQ")
    # Trees go to soft zones in proportion to their longest side
    hosts = [z for z in zs if z.type in ("planting", "lawn")]
    split = {}
    if trees:
        if not hosts:
            raise ValueError("Trees need a lawn or planting zone")
        canopy = (irrigation.DEFAULTS | (settings or {}))["tree_canopy_m"]
        wide = [z for z in hosts if min(z.w, z.h) >= canopy]
        if wide:
            hosts = wide
        else:
            warnings.append(f"Every green strip is narrower than the {canopy:g} m tree canopy; use columnar species or wider beds")
        tot = sum(max(z.w, z.h) for z in hosts)
        raw = {z.name: trees * max(z.w, z.h) / tot for z in hosts}
        split = {k: int(v) for k, v in raw.items()}
        for k in sorted(raw, key=lambda k: split[k] - raw[k])[:trees - sum(split.values())]:
            split[k] += 1
    irr = irrigation.design(site, b, zs, split, eto, tuple(source), settings)
    if irr:
        warnings += irr.pop("warnings")
    bd = b.dict() | {"floors": floors, "built_up_area_m2": round(b.area * floors, 2)} if b else None
    ms, inside = None, {}
    if b:
        st = mep.DEFAULTS | (mep_settings or {})
        inside = finishes.quantities(room_rects, bd, chosen, st["floor_height_m"], st["window_wall_ratio"], grade)
        ms, q, w = mep.design(room_rects, bd, chosen["ac"], st, irr["pump"]["shaft_kw"] if irr else 0, lights)
        inside |= q
        warnings += w
    boq = _boq(b, inside, 2 * (site_w + site_d), zs, trees, lights, irr)
    assumptions = [
        "Concept design only. Not for construction, permit or structural use; a licensed engineer must develop and check it.",
        "Rooms are area blocks, not a furnished or code-checked plan. Finishes are measured from these blocks at the stated ceiling height.",
        "Cooling is a steady peak estimate per room with the stated outdoor design temperature; confirm with a full hourly load calculation.",
        "Cables: copper, PVC, method B1 ratings with the stated derating and voltage-drop limits; the electrical designer must confirm against the local code and utility rules.",
        "Plumbing pipe lengths are allowances per wet room, not measured routes.",
        "Site and zones are rectangles; levels are flat except the stated static lift.",
        f"Peak ETo {eto} mm/day - {eto_source}",
        "Crop factors, efficiencies, precipitation rates, emitter flows and pressures are design settings listed below; replace them with datasheet values.",
        "Pipe bores are nominal SDR17 values. Pump duty is a calculated point, not a selected model."]
    return dict(name=name, site=site.dict(), building=bd, grade=grade, materials=chosen, mep=ms,
                rooms=room_rects, zones=[z.dict() for z in zs], trees=split, irrigation=irr, boq=boq, warnings=warnings, assumptions=assumptions)


def _boq(b, inside, wall_m, zs, trees, lights, irr):
    items = []

    def add(code, qty, note=""):
        if qty > 0:
            items.append(dict(code=code, qty=round(qty, 2), note=note))
    if b:
        for code in (c for c in ITEMS if c in inside):
            add(code, inside[code])
        add("BOUNDARY_WALL", wall_m)
    area = lambda t: sum(z.area for z in zs if z.type == t)
    add("PAVING_STONE", area("paving_stone"))
    add("PAVING_INTERLOCK", area("paving_interlock"))
    add("TURF_NATURAL", area("lawn"))
    add("GRASS_ARTIFICIAL", area("artificial_grass"))
    add("PLANTING_BED", area("planting"))
    add("TREE_SMALL", trees)
    add("LIGHT_POINT", lights)
    if irr:
        kinds = {v["zone"]: v["kind"] for v in irr["valves"] if v["kind"] != "bubbler"}
        add("IRR_SPRAY_SYSTEM", sum(z.area for z in zs if kinds.get(z.name) in ("spray", "rotor")))
        add("IRR_DRIP_SYSTEM", sum(z.area for z in zs if kinds.get(z.name) == "drip"))
        q = irr["quantities"]
        add("IRR_SPRAY_HEAD", q["spray"]); add("IRR_ROTOR_HEAD", q["rotor"]); add("IRR_BUBBLER", q["bubbler"])
        add("IRR_DRIPLINE_16", q["dripline_m"] * 1.05, "5% waste included")
        for dn, ln in q["pipes_m"].items():
            add(f"IRR_PIPE_HDPE_{dn}", ln * 1.05, "5% waste included")
        add("IRR_VALVE", q["valves"]); add("IRR_CONTROLLER", 1, f"{q['valves']} stations"); add("IRR_FILTER", 1)
        p = irr["pump"]
        add("IRR_PUMP", 1, f"{p['flow_m3h']} m3/h at {p['head_m']} m")
        add("IRR_TANK_M3", irr["storage_m3"], "Peak-day demand x storage days")
    return items
