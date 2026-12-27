"""MCP server entry point (stdio)."""
import json
import os
import re
from importlib import metadata
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from . import blocks, cadbridge, climate, finishes, geo, irrigation, library, mep, outputs, pricing, project
from .catalogue import ITEMS
from .program import KINDS

REPOSITORY = os.environ.get("VILLA_MCP_REPOSITORY", "amrgamal1611-boop/GGC-Landscape-mcp")  # "owner/name" on GitHub, for the update check
FALLBACK_ETO = 10.0
ZoneType = Literal["lawn", "planting", "paving_stone", "paving_interlock", "artificial_grass"]
Pos = Annotated[float, Field(gt=0, le=250)]
Coord = Annotated[float, Field(ge=0, le=250)]

mcp = MCPServer("villa_landscape_mcp", instructions=(
    "Concept design, load calculations and BOQ for villas, palaces and small gardens. Reply in the user's language; lengths are metres.\n"
    "Flow: 1) villa_create_project. 2) Ask the user once whether to choose materials with you or let you decide. To choose: call villa_material_questions and ask "
    "3-4 questions at a time in plain words. To decide automatically: keep the grade defaults. 3) villa_price_project with only the country. "
    "4) For every later change call villa_revise_project and tell the user what changed. 5) villa_export_map places the plan on Google Maps; "
    "villa_cad_script gives a script for the OmniBridge MCP (cad_modify) to draw in AutoCAD, SketchUp or Revit.\n"
    "Never invent a rate for an UNPRICED item: report it and ask for a supplier quote or a rates CSV. When complete is false say that totals exclude unpriced items. "
    "Always say that the design is concept only and needs licensed engineers before construction."))


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Room(_M):
    name: str = Field(min_length=1, max_length=60)
    area: float = Field(gt=0, le=5000, description="m2")
    floor: int = Field(0, ge=0, le=5, description="0 = ground floor")
    kind: Literal[tuple(k for k in KINDS if k != "circulation")] = Field(description="Drives cooling, sockets, plumbing and finishes")


class Zone(_M):
    name: str = Field(min_length=1, max_length=60)
    type: ZoneType
    x: Coord
    y: Coord
    w: Pos
    h: Pos


class Setbacks(_M):
    front: Coord
    back: Coord
    left: Coord
    right: Coord


class Uses(_M):
    front: ZoneType = "paving_stone"
    back: ZoneType = "lawn"
    left: ZoneType = "planting"
    right: ZoneType = "planting"


class Item(_M):
    code: str
    qty: float = Field(gt=0, le=1e9)
    note: str = Field("", max_length=300)


def _root():
    d = Path(os.environ.get("VILLA_MCP_OUTPUT", "~/villa-landscape-output")).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(name):
    s = re.sub(r"[^\w-]+", "-", name.strip()).strip("-_")[:60]
    if not s:
        raise ValueError("Name needs at least one letter or digit")
    return s


RO = {"readOnlyHint": True, "openWorldHint": False}
WR = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


@mcp.tool(name="villa_about", annotations={"readOnlyHint": True, "openWorldHint": True})
def about(check_update: bool = True) -> dict[str, Any]:
    """Version, owner and licence of this tool, and whether a newer release is available. Sends no project data."""
    out = dict(name="Villa & Landscape MCP", version=metadata.version("villa-landscape-mcp"), owner="Gulf Gardens Company", contact="info@ggc-contracting.com",
               licence="PolyForm Perimeter 1.0.1 (free to use in your projects; not for a competing product)")
    if check_update and REPOSITORY:
        try:
            r = httpx.get(f"https://api.github.com/repos/{REPOSITORY}/releases/latest", timeout=10, follow_redirects=True)
            r.raise_for_status()
            latest = r.json()["tag_name"].lstrip("v")
            num = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
            newer = num(latest) > num(out["version"])
            out |= dict(latest=latest, update_available=newer)
            if newer:
                out["update"] = f"https://github.com/{REPOSITORY}/releases/latest"
        except Exception as e:
            out["update_check"] = f"not available ({type(e).__name__})"
    return out


@mcp.tool(name="villa_list_countries", annotations=RO)
def list_countries() -> dict[str, Any]:
    """List supported countries with currency, VAT and how many public benchmark rates each has."""
    return {"countries": [dict(code=p["code"], name_en=p["name_en"], name_ar=p["name_ar"], currency=p["currency"], vat_pct=p["vat_pct"],
                               vat_checked=p["vat_checked"], benchmark_rates=[r["code"] for r in p["rates"]]) for p in pricing.countries().values()]}


@mcp.tool(name="villa_list_items", annotations=RO)
def list_items() -> dict[str, Any]:
    """List BOQ item codes with bilingual descriptions and units, for use in villa_price_boq and rates files."""
    return {"items": [dict(code=c, section=s, en=e, ar=a, unit=u) for c, (s, e, a, u) in ITEMS.items()]}


@mcp.tool(name="villa_get_peak_eto", annotations={"readOnlyHint": True, "openWorldHint": True})
def get_peak_eto(lat: Annotated[float, Field(ge=-60, le=60)], lon: Annotated[float, Field(ge=-180, le=180)],
                 years: Annotated[int, Field(ge=1, le=10)] = 3) -> dict[str, Any]:
    """Peak-month reference evapotranspiration (mm/day) for a location: NASA POWER data through FAO-56 Penman-Monteith."""
    return climate.fetch_eto(lat, lon, years)


@mcp.tool(name="villa_calculate_pipe", annotations=RO)
def calculate_pipe(flow_m3h: Annotated[float, Field(gt=0, le=500)], length_m: Annotated[float, Field(gt=0, le=20000)],
                   outlets: Annotated[int, Field(ge=1, le=2000)] = 1, max_velocity_ms: Annotated[float, Field(gt=0, le=3)] = 1.5) -> dict[str, Any]:
    """Size one HDPE PE100 PN10 pipe by velocity and return Hazen-Williams friction loss. outlets > 1 applies the Christiansen factor."""
    dn = irrigation.pick_dn(flow_m3h, max_velocity_ms)
    bore, f = irrigation.pe_id(dn), irrigation.christiansen(outlets)
    return dict(dn=dn, nominal_bore_mm=round(bore, 1), velocity_ms=round(irrigation.velocity(flow_m3h, bore), 2),
                friction_loss_m=round(irrigation.hw_loss(flow_m3h, bore, length_m) * f, 3), christiansen_f=round(f, 3), c=irrigation.C_PE)


class Materials(_M):
    """Unset keys follow the grade."""
    floor_main: Literal["ceramic", "porcelain", "marble", "parquet"] | None = None
    floor_bedrooms: Literal["ceramic", "porcelain", "marble", "parquet"] | None = None
    wet_areas: Literal["ceramic", "porcelain", "marble"] | None = None
    walls: Literal["paint", "wallpaper"] | None = None
    ceilings: Literal["paint", "gypsum_flat", "gypsum_decor"] | None = None
    facade: Literal["paint", "stone", "porcelain"] | None = None
    windows: Literal["upvc", "aluminium"] | None = None
    doors: Literal["wpc", "veneer", "solid"] | None = None
    ac: Literal["split", "ducted"] | None = None


class Inputs(_M):
    name: str = Field(min_length=1, max_length=80, description="Project name")
    country: str = Field(description="Code or name, e.g. SA, Saudi Arabia, السعودية. Sets climate defaults")
    site_width: Pos
    site_depth: Pos
    setbacks: Setbacks | None = Field(None, description="Building setbacks. Omit for a garden without a building")
    floors: int = Field(2, ge=1, le=5)
    bedrooms: int = Field(4, ge=1, le=20, description="Used for the automatic room programme when rooms is empty")
    rooms: list[Room] = Field([], max_length=120, description="Exact programme; leave 15-20% of each floor for walls and circulation. Empty = automatic")
    grade: Literal["economy", "standard", "luxury"] = "standard"
    materials: Materials = Materials()
    uses: Uses = Field(Uses(), description="Use of each strip around the building, when zones is empty")
    zones: list[Zone] = Field([], max_length=60, description="Exact landscape rectangles; origin is the front-left site corner")
    trees: int = Field(0, ge=0, le=500)
    light_points: int = Field(0, ge=0, le=1000, description="Garden light points")
    water_source: tuple[Coord, Coord] = Field((0.5, 0.5), description="x, y of the irrigation pump/tank")
    eto_mm_day: float | None = Field(None, gt=0, le=25, description="Peak ETo. Omit to fetch it")
    location: str | None = Field(None, max_length=2000, description="Google Maps link or 'lat, lon' of the site centre")
    irrigation_settings: dict[str, float] = Field({}, description='Overrides, e.g. {"max_valve_flow_m3h": 8, "static_lift_m": 3}')
    mep_settings: dict[str, float] = Field({}, description='Overrides, e.g. {"outdoor_c": 48, "ev_charger_kw": 7.4, "floor_height_m": 3.6}')


def _check_settings(given, defaults, label, zero_ok):
    bad = set(given) - set(defaults)
    if bad:
        raise ValueError(f"Unknown {label}: {', '.join(sorted(bad))}. Valid: {', '.join(defaults)}")
    for k, v in given.items():
        if v < 0 or (v == 0 and k not in zero_ok):
            raise ValueError(f"{label} {k} must be positive")


def _build(i: Inputs):
    c = pricing.get_country(i.country)
    _check_settings(i.irrigation_settings, irrigation.DEFAULTS, "irrigation_settings",
                    {"static_lift_m", "minor_loss_pct", "head_safety_pct", "valve_loss_bar", "filter_loss_bar", "storage_days"})
    _check_settings(i.mep_settings, mep.DEFAULTS, "mep_settings", {"ev_charger_kw", "humidity_diff_gkg", "solar_w_m2", "cooling_safety_pct"})
    settings = {k: max(1, int(v)) if k == "bubblers_per_tree" else v for k, v in i.irrigation_settings.items()}
    names = [z.name for z in i.zones]
    if len(names) != len(set(names)):
        raise ValueError("Zone names must be unique")
    if i.water_source[0] > i.site_width or i.water_source[1] > i.site_depth:
        raise ValueError("Water source is outside the site")
    extra = []
    at = geo.parse_link(i.location) if i.location else None
    if i.eto_mm_day:
        eto, src = i.eto_mm_day, "given by the user"
    else:
        pt = c["climate_point"]
        try:
            r = climate.fetch_eto(*(at or (pt["lat"], pt["lon"])))
            eto, src = r["peak_eto_mm_day"], r["source"] + (f" at {at[0]}, {at[1]}" if at else f" at {pt['city']}")
        except Exception as e:
            eto, src = FALLBACK_ETO, "ASSUMPTION: climate data could not be fetched"
            extra.append(f"Peak ETo is an assumed {FALLBACK_ETO} mm/day ({type(e).__name__}). Provide eto_mm_day before relying on pump, tank or runtimes.")
    ms = {"outdoor_c": c["outdoor_design_c"], "humidity_diff_gkg": 11.0 if c["coastal"] else 5.0} | i.mep_settings
    if i.setbacks and "outdoor_c" not in i.mep_settings:
        extra.append(f"Outdoor design temperature {ms['outdoor_c']} C and humidity are country-level assumptions; set outdoor_c and humidity_diff_gkg for the city"
                     + (" (raise humidity to about 11 g/kg for Jeddah, Dammam and other coastal cities)." if c["code"] == "SA" else "."))
    p = project.build(i.name, i.site_width, i.site_depth, i.setbacks.model_dump() if i.setbacks else None, i.floors, [r.model_dump() for r in i.rooms],
                      i.uses.model_dump(), [z.model_dump() for z in i.zones], i.trees, i.light_points, eto, src, i.water_source, settings,
                      i.bedrooms, i.grade, i.materials.model_dump(exclude_none=True), ms)
    p["warnings"] = extra + p["warnings"]
    # Keep the fetched value so that later revisions compare like with like
    p["inputs"] = i.model_dump(mode="json") | ({"eto_mm_day": eto} if not extra or eto != FALLBACK_ETO else {})
    return p


def _save(p, slug, revision):
    d = _root() / slug
    d.mkdir(exist_ok=True)
    p["revision"] = revision
    text = json.dumps(p, ensure_ascii=False, indent=1)
    outputs.write_dxf(p, d / "plan.dxf")
    outputs.write_png(p, d / "plan.png")
    (d / f"project_r{revision}.json").write_text(text, "utf-8")
    (d / "project.json").write_text(text, "utf-8")
    irr, m = p["irrigation"], p["mep"]
    out = dict(project_id=slug, revision=revision, building=p["building"], grade=p["grade"], materials=p["materials"],
               rooms=[{k: r[k] for k in ("name", "kind", "floor", "area_m2")} for r in p["rooms"]],
               zones=[{k: z[k] for k in ("name", "type", "area_m2")} for z in p["zones"]], boq=p["boq"], warnings=p["warnings"], assumptions=p["assumptions"],
               irrigation=irr and {k: irr[k] for k in ("eto_mm_day", "peak_daily_demand_m3", "storage_m3", "daily_runtime_h", "shifts", "pump", "quantities")},
               files=[str(d / f) for f in ("plan.dxf", "plan.png", "project.json")])
    if m:
        out["hvac"] = {k: v for k, v in m["hvac"].items() if k != "rooms"} | {"rooms": [{k: l[k] for k in ("room", "floor", "load_tr", "units", "unit_btu")} for l in m["hvac"]["rooms"]]}
        out["electrical"] = {k: v for k, v in m["electrical"].items() if k != "circuits"} | {"circuit_count": len(m["electrical"]["circuits"])}
        out["water"] = m["water"]
    return out


def _load(project_id):
    slug = _slug(project_id)
    f = _root() / slug / "project.json"
    if not f.is_file():
        raise ValueError(f"Project '{project_id}' not found. Create it with villa_create_project.")
    return slug, json.loads(f.read_text("utf-8"))


@mcp.tool(name="villa_create_project", annotations=WR | {"openWorldHint": True, "idempotentHint": False})
def create_project(inputs: Inputs) -> dict[str, Any]:
    """Create a concept villa, palace or garden: rooms, landscape, irrigation hydraulics, cooling and electrical loads, and an unpriced BOQ.

    Writes plan.dxf, plan.png and project.json. Next: offer material choices or automatic selection, then villa_price_project.
    """
    slug = _slug(inputs.name)
    if (_root() / slug / "project.json").exists():
        raise ValueError(f"Project '{slug}' already exists. Change it with villa_revise_project, or use another name.")
    return _save(_build(inputs), slug, 1)


@mcp.tool(name="villa_material_questions", annotations=RO)
def material_questions(country: str, grade: Literal["economy", "standard", "luxury"] = "standard") -> dict[str, Any]:
    """Material choices to discuss with the user: bilingual questions, options, the automatic choice, and public rates where known."""
    c = pricing.get_country(country)
    rates = pricing.load_rates(c)
    auto = finishes.resolve(grade, {})
    out = []
    for key, (en, ar, options, _) in finishes.CHOICES.items():
        opts = []
        for o, code in options.items():
            r = rates.get(code)
            opts.append(dict(option=o, rate=f"{r['low']:g}-{r['high']:g} {c['currency']}/{ITEMS[code][3]}" if r else None))
        out.append(dict(key=key, question_en=en, question_ar=ar, automatic=auto[key], options=opts))
    return dict(questions=out, how="Ask 3-4 at a time, then send the answers in changes.materials of villa_revise_project. Unanswered keys stay automatic.")


class RoomChange(_M):
    name: str
    floor: int = Field(0, ge=0, le=5)
    area: float | None = Field(None, gt=0, le=5000)
    kind: str | None = None
    rename: str | None = Field(None, min_length=1, max_length=60)
    remove: bool = False


@mcp.tool(name="villa_revise_project", annotations=WR | {"openWorldHint": True, "idempotentHint": False})
def revise_project(project_id: str,
                   changes: Annotated[dict, Field(description="Any villa_create_project fields to change, e.g. {\"trees\": 12, \"materials\": {\"floor_main\": \"marble\"}}. Nested objects are merged; lists are replaced")] = {},
                   room_changes: Annotated[list[RoomChange], Field(max_length=60, description="Resize, retype, rename, remove or add single rooms")] = []) -> dict[str, Any]:
    """Apply requested changes, rebuild everything, keep the earlier revision, and return the quantity differences."""
    slug, old = _load(project_id)
    data = old["inputs"]
    if "name" in changes:
        raise ValueError("The name identifies the project and cannot be changed")
    if changes.get("location") and "eto_mm_day" not in changes:
        data["eto_mm_day"] = None  # new place, new climate
    for k, v in changes.items():
        data[k] = data[k] | v if isinstance(v, dict) and isinstance(data.get(k), dict) else v
    if room_changes:
        rooms = {(r["name"], r["floor"]): r for r in (data["rooms"] or [dict(name=r["name"], kind=r["kind"], floor=r["floor"], area=r["area_m2"])
                                                                     for r in old["rooms"] if r["kind"] != "circulation"])}
        for ch in room_changes:
            key = (ch.name, ch.floor)
            if ch.remove:
                if rooms.pop(key, None) is None:
                    raise ValueError(f"No room '{ch.name}' on floor {ch.floor}")
            elif key in rooms:
                rooms[key] |= {k: v for k, v in (("area", ch.area), ("kind", ch.kind), ("name", ch.rename)) if v}
            elif ch.area and ch.kind:
                rooms[key] = dict(name=ch.name, floor=ch.floor, area=ch.area, kind=ch.kind)
            else:
                raise ValueError(f"No room '{ch.name}' on floor {ch.floor}. To add it, give area and kind.")
        data["rooms"] = list(rooms.values())
    p = _build(Inputs.model_validate(data))
    before, after = ({i["code"]: i["qty"] for i in x["boq"]} for x in (old, p))
    diff = [dict(code=c, unit=ITEMS[c][3], before=before.get(c, 0), after=after.get(c, 0), change=round(after.get(c, 0) - before.get(c, 0), 2))
            for c in ITEMS if before.get(c, 0) != after.get(c, 0)]
    return {"quantity_changes": diff} | _save(p, slug, old["revision"] + 1)


@mcp.tool(name="villa_export_map", annotations=WR)
def export_map(project_id: str, location: Annotated[str | None, Field(max_length=2000, description="Google Maps link or 'lat, lon' of the site CENTRE. Default: the project location")] = None,
               front_to_back_bearing: Annotated[float, Field(ge=0, lt=360, description="Compass direction from the street front to the back: 0 north, 90 east")] = 0,
               theme: Annotated[Literal["map", "satellite"], Field(description="map: muted colours for the default map; satellite: brighter colours")] = "map") -> dict[str, Any]:
    """Place the plan on Google Maps as a KMZ (import in Google My Maps or open in Google Earth), in colours that suit the background."""
    slug, p = _load(project_id)
    loc = location or p["inputs"].get("location")
    if not loc:
        raise ValueError("Give the site location: a Google Maps link or 'lat, lon' of the site centre")
    lat, lon = geo.parse_link(loc)
    out = _root() / slug / f"map_{theme}.kmz"
    geo.write_kmz(p, out, lat, lon, front_to_back_bearing, theme)
    return dict(file=str(out), centre=[lat, lon], check_place=f"https://www.google.com/maps/search/?api=1&query={lat},{lon}",
                how="Open https://www.google.com/maps/d/ , create a map, Import, and choose the KMZ. It then appears in the Google Maps app under Saved > Maps.",
                note="Position is as accurate as the given point and bearing. It is not a survey; set out from official coordinates.")


@mcp.tool(name="villa_cad_script", annotations=WR)
def cad_script(project_id: str, app: Literal["autocad", "sketchup", "revit"]) -> dict[str, Any]:
    """Script that draws the project in an open CAD app through the OmniBridge MCP. Pass `code` to its cad_modify tool with app = `app`, then check with cad_screenshot."""
    slug, p = _load(project_id)
    if app == "revit" and not p["building"]:
        raise ValueError("The Revit script draws building walls; this project has no building")
    h = p["mep"]["settings"]["floor_height_m"] if p["mep"] else 3.2
    code = cadbridge.autocad(_root() / slug / "plan.dxf") if app == "autocad" else getattr(cadbridge, app)(p, h)
    out = _root() / slug / f"{app}{'.rb' if app == 'sketchup' else '.py'}"
    out.write_text(code, "utf-8")
    return dict(app=app, tool="cad_modify (OmniBridge MCP)", code=code, file=str(out),
                note="Needs OmniBridge on the same Windows PC. Work on a copy or a new file; the Revit script adds levels and walls to the open model.")


@mcp.tool(name="villa_list_blocks", annotations=RO)
def list_blocks() -> dict[str, Any]:
    """CAD block names the drawings use. A DXF library with same-named blocks (VILLA_MCP_BLOCKS) replaces the simple built-in symbols."""
    return dict(blocks=blocks.NAMES, library=os.environ.get("VILLA_MCP_BLOCKS"), rule="Metres, or $INSUNITS set to mm/cm/m; insertion point at the symbol centre")


@mcp.tool(name="villa_export_blocks", annotations=WR)
def export_blocks() -> dict[str, Any]:
    """Write a DXF library of planting and irrigation symbols (trees, palm, shrubs, sprinklers, valves, filters, pumps, controllers) for AutoCAD."""
    out = _root() / "villa-landscape-blocks.dxf"
    return dict(blocks=library.write(out), file=str(out), units="metres")


@mcp.tool(name="villa_list_irrigation_products", annotations=RO)
def list_irrigation_products(brand: Literal["Hunter", "Rain Bird"] | None = None, kind: Annotated[str | None, Field(description="e.g. valve, rotor, rotary_nozzle, dripline, controller, battery_controller")] = None) -> dict[str, Any]:
    """Hunter and Rain Bird product families with their CAD block. Quote performance only where it is listed; otherwise ask for the datasheet."""
    return library.products(brand, kind)


Basis = Annotated[dict[Literal["building", "irrigation"], Literal["auto", "elemental", "detailed"]], Field(description="Per m2 (elemental) or per component (detailed). auto uses detailed only when every component has a rate")]
Csv = Annotated[str | None, Field(description="Private rates CSV path; overrides public benchmarks. Default: VILLA_MCP_RATES")]
Markup = Annotated[float, Field(ge=0, le=200, description="Overhead + profit + contingency, applied only to rates marked 'cost'")]


@mcp.tool(name="villa_price_project", annotations=WR)
def price_project(project_id: str, country: Annotated[str, Field(description="Code or name, e.g. SA")], basis: Basis = {},
                  rates_csv: Csv = None, markup_pct: Markup = 0) -> dict[str, Any]:
    """Price a created project for a country and write a BOQ workbook with live formulas. Only the country is required.

    Returns a low-high range, unpriced items and sources. Totals cover priced items only when complete is false.
    """
    slug, p = _load(project_id)
    c = pricing.get_country(country)
    res = pricing.price(p["boq"], c, pricing.load_rates(c, rates_csv), basis, markup_pct)
    out = _root() / slug / f"BOQ_{c['code']}_r{p['revision']}.xlsx"
    outputs.write_xlsx(res, out, p["name"], p)
    return res | {"file": str(out)}


@mcp.tool(name="villa_price_boq", annotations=WR)
def price_boq(name: Annotated[str, Field(min_length=1, max_length=80)], country: str, items: Annotated[list[Item], Field(min_length=1, max_length=500)],
              basis: Basis = {}, rates_csv: Csv = None, markup_pct: Markup = 0) -> dict[str, Any]:
    """Price measured quantities (e.g. from a drawing takeoff) for a country, without designing. Codes come from villa_list_items."""
    slug = _slug(name)
    c = pricing.get_country(country)
    res = pricing.price([i.model_dump() for i in items], c, pricing.load_rates(c, rates_csv), basis, markup_pct)
    out = _root() / f"BOQ_{slug}_{c['code']}.xlsx"
    outputs.write_xlsx(res, out, name)
    return res | {"file": str(out)}


@mcp.tool(name="villa_export_rates_template", annotations=WR | {"idempotentHint": False})
def export_rates_template(country: str) -> dict[str, Any]:
    """Write a CSV template of all item codes, prefilled with public benchmarks, for the user's own private rates."""
    c = pricing.get_country(country)
    f = _root() / f"rates_{c['code']}.csv"
    if f.exists():
        raise ValueError(f"{f} already exists. It was left unchanged so your rates are not lost; rename it to get a new template.")
    pricing.write_template(c, f)
    return {"file": str(f), "currency": c["currency"], "next": "Fill low/high, set kind to 'sell' or 'cost', then pass the path as rates_csv."}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
