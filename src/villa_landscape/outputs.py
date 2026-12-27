"""DXF, PNG and XLSX writers."""
import os

import ezdxf
from ezdxf.enums import TextEntityAlignment as Align
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import blocks

CREDIT = "Made with Villa & Landscape MCP by Gulf Gardens Company | concept only, not for construction"
COMPANY = os.environ.get("VILLA_MCP_COMPANY", "")  # the user's own company, shown on their files
FILL = {"lawn": "#A9CF8B", "planting": "#5F9259", "paving_stone": "#DCCFB8", "paving_interlock": "#CDC6BE", "artificial_grass": "#C7DE9F"}
ACI = {"lawn": 82, "planting": 94, "paving_stone": 33, "paving_interlock": 9, "artificial_grass": 62}
HEAD = {"spray": "#1F6FB2", "rotor": "#7A3FA0", "bubbler": "#B5451B"}


FURNITURE = {"bedroom": ["VL_BED"], "master": ["VL_BED"], "living": ["VL_SOFA"], "majlis": ["VL_SOFA"], "dining": ["VL_DINING"],
             "bathroom": ["VL_WC", "VL_BASIN"], "wc": ["VL_WC", "VL_BASIN"], "kitchen": ["VL_SINK", "VL_COOKER"], "laundry": ["VL_WASHER"], "garage": ["VL_CAR"]}


def _furnish(r):
    """(block, x, y, rotation) along the room axis, only where the symbols fit."""
    names = FURNITURE.get(r["kind"], [])
    along_x, out, pos = r["w"] >= r["h"], [], 0.0
    lng, sht = max(r["w"], r["h"]), min(r["w"], r["h"])
    turn = lambda n: along_x != (blocks.SIZE[n][0] >= blocks.SIZE[n][1])
    size = [(max(blocks.SIZE[n]), min(blocks.SIZE[n])) for n in names]
    total = sum(a for a, _ in size) + .3 * (len(size) - 1)
    if not names or total > lng - .4 or max(b for _, b in size) > sht - .4:
        return out
    start = (lng - total) / 2
    for n, (a, _) in zip(names, size):
        c = start + pos + a / 2
        out.append((n, r["x"] + (c if along_x else r["w"] / 2), r["y"] + (r["h"] / 2 if along_x else c), 90 if turn(n) else 0))
        pos += a + .3
    return out


def _spray(x, y, z):
    """Block and rotation of a spray head from its place in the zone: corner, edge or inside."""
    e = 1e-6
    l, r, b, t = abs(x - z["x"]) < e, abs(x - z["x"] - z["w"]) < e, abs(y - z["y"]) < e, abs(y - z["y"] - z["h"]) < e
    if (l or r) and (b or t):
        return "VL_SPRAY_Q", (0 if l else 90) if b else (270 if l else 180)
    for hit, rot in ((b, 0), (r, 90), (t, 180), (l, 270)):
        if hit:
            return "VL_SPRAY_H", rot
    return "VL_SPRAY", 0


def write_dxf(p, path):
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 6
    ms = doc.modelspace()
    for n, c in (("SITE", 7), ("A-BUILDING", 1), ("A-ROOMS", 8), ("L-TREES", 3), ("I-MAIN", 5), ("I-LATERAL", 4), ("I-HEADS", 6), ("I-VALVES", 2), ("A-FURN", 8), ("M-HVAC", 5), ("E-POWER", 1), ("TEXT", 7)):
        doc.layers.add(n, color=c)
    th = max(p["site"]["w"], p["site"]["h"]) / 110
    scale = blocks.install(doc)

    def put(name, x, y, layer, k=1.0, rot=0):
        ms.add_blockref(name, (x, y), dxfattribs={"layer": layer, "xscale": k * scale[name], "yscale": k * scale[name], "rotation": rot})

    def rect(r, layer, dx=0.0):
        x, y = r["x"] + dx, r["y"]
        ms.add_lwpolyline([(x, y), (x + r["w"], y), (x + r["w"], y + r["h"]), (x, y + r["h"])], close=True, dxfattribs={"layer": layer})

    def text(s, x, y, h=th):
        ms.add_text(s, dxfattribs={"layer": "TEXT", "height": h}).set_placement((x, y), align=Align.MIDDLE_CENTER)
    rect(p["site"], "SITE")
    for z in p["zones"]:
        layer = "L-" + z["type"].upper()
        if layer not in doc.layers:
            doc.layers.add(layer, color=ACI[z["type"]])
        rect(z, layer)
        text(f"{z['name']} {z['area_m2']} m2", z["x"] + z["w"] / 2, z["y"] + z["h"] / 2)
    if p["building"]:
        rect(p["building"], "A-BUILDING")
        b = p["building"]
        text("BUILDING", b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    cooling = {(l["room"], l["floor"]): l for l in p["mep"]["hvac"]["rooms"]} if p["mep"] else {}
    for r in p["rooms"]:  # floors drawn beside the site plan
        dx = (p["site"]["w"] + 5) * (r["floor"] + 1)
        rect(r, "A-ROOMS", dx)
        t = min(th * .8, r["w"] / 9)
        text(f"{r['name']} {r['area_m2']} m2", r["x"] + dx + r["w"] / 2, r["y"] + r["h"] - t, t)
        for n, x, y, rot in _furnish(r):
            put(n, x + dx, y, "A-FURN", 1, rot)
        ac = cooling.get((r["name"], r["floor"]))
        if ac:
            put("VL_AC", r["x"] + dx + r["w"] / 2, r["y"] + .3, "M-HVAC", min(1, r["w"] / 2))
            text(f"{ac['units']} x {ac['unit_btu'] // 1000}k BTU", r["x"] + dx + r["w"] / 2, r["y"] + .3 + t * 1.2, t * .8)
    if p["mep"]:
        b = p["building"]
        for f in range(b["floors"]):
            put("VL_DB", b["x"] + b["w"] / 2 + (p["site"]["w"] + 5) * (f + 1), b["y"] + b["h"] / 2, "E-POWER")
        front = max((z for z in p["zones"] if z["type"].startswith("paving")), key=lambda z: z["area_m2"], default=None)
        if front and front["w"] > 3 and front["h"] > 4.8:
            put("VL_CAR", front["x"] + front["w"] * .7, front["y"] + front["h"] / 2, "A-FURN")
    irr = p["irrigation"]
    if irr:
        for m in irr["mains"]:
            ms.add_line(m["start"], m["end"], dxfattribs={"layer": "I-MAIN"})
            text(f"DN{m['dn']}", (m["start"][0] + m["end"][0]) / 2, (m["start"][1] + m["end"][1]) / 2 + th * .6, th * .6)
        for v in irr["valves"]:
            for l in v["laterals"]:
                ms.add_line(l[0], l[1], dxfattribs={"layer": "I-LATERAL"})
            zone = next(z for z in p["zones"] if z["name"] == v["zone"])
            for x, y, _ in v["heads"]:
                if v["kind"] == "bubbler":
                    put("VL_TREE", x, y, "L-TREES", irr["settings"]["tree_canopy_m"] / 2)
                else:
                    n, rot = ("VL_ROTOR", 0) if v["kind"] == "rotor" else _spray(x, y, zone)
                    put(n, x, y, "I-HEADS", 1, rot)
            put("VL_VALVE", *v["at"], "I-VALVES")
            text(v["id"], v["at"][0] + th * 1.6, v["at"][1] + th, th * .8)
    if irr:
        put("VL_SOURCE", *irr["source"], "I-MAIN")
        put("VL_CONTROLLER", irr["source"][0] + 1, irr["source"][1], "I-VALVES")
    text(CREDIT, p["site"]["w"] / 2, -th * 2.5, th * .7)
    doc.saveas(path)


def write_png(p, path):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.patches import Circle, Patch, Rectangle
    floors = sorted({r["floor"] for r in p["rooms"]})
    n = 1 + len(floors)
    s = p["site"]
    height = max(5.0, min(11.0, 7.0 * s["h"] / s["w"]))
    fig = Figure(figsize=(7.6 * n, height + 1.6), layout="constrained")
    axes = fig.subplots(1, n, squeeze=False)[0]
    ax = axes[0]
    for z in p["zones"]:
        ax.add_patch(Rectangle((z["x"], z["y"]), z["w"], z["h"], fc=FILL[z["type"]], ec="white", lw=1))
    if p["building"]:
        b = p["building"]
        ax.add_patch(Rectangle((b["x"], b["y"]), b["w"], b["h"], fc="#F4F4F2", ec="#333", lw=1.6))
        ax.text(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2, f"Building\n{b['area_m2']} m² × {b['floors']} fl.", ha="center", va="center", fontsize=9)
    keys = [Patch(fc=FILL[t], label=t.replace("_", " ")) for t in dict.fromkeys(z["type"] for z in p["zones"])]
    irr = p["irrigation"]
    if irr:
        for v in irr["valves"]:
            for l in v["laterals"]:
                ax.plot(*zip(*l), color="#5AA0D6", lw=.8, zorder=3)
            if v["kind"] == "bubbler":
                for x, y, _ in v["heads"]:
                    ax.add_patch(Circle((x, y), irr["settings"]["tree_canopy_m"] / 2, fc="#2F6B3580", ec="#1E4A24", lw=.6, zorder=4))
            if v["heads"]:
                ax.scatter([h[0] for h in v["heads"]], [h[1] for h in v["heads"]], s=9, color=HEAD[v["kind"]], zorder=5)
        for m in irr["mains"]:
            ax.plot(*zip(m["start"], m["end"]), color="#0B3C6F", lw=2.2, zorder=4)
        at = {}
        for v in irr["valves"]:
            at.setdefault(tuple(v["at"]), []).append(v["id"])
        for (x, y), ids in at.items():
            ax.scatter(x, y, marker="D", s=30, color="#F2B705", ec="k", lw=.5, zorder=6)
            ax.annotate(", ".join(ids), (x, y), xytext=(6, 5), textcoords="offset points", fontsize=7, zorder=7, bbox=dict(fc="white", ec="none", alpha=.75, pad=.8))
        ax.scatter(*irr["source"], marker="s", s=70, color="#C0392B", ec="k", lw=.5, zorder=6)
        keys += [Line2D([], [], color="#0B3C6F", lw=2.2, label="mainline"), Line2D([], [], color="#5AA0D6", lw=1, label="lateral / header"),
                 Line2D([], [], marker="D", color="none", mfc="#F2B705", mec="k", label="valve"), Line2D([], [], marker="s", color="none", mfc="#C0392B", mec="k", label="source")]
        keys += [Line2D([], [], marker="o", color="none", mfc=HEAD[k], mec="none", label=k) for k in HEAD if any(v["kind"] == k for v in irr["valves"])]
    ax.set_title(f"{p['name']} - concept site and irrigation plan", fontsize=11)
    ax.legend(handles=keys, loc="upper center", bbox_to_anchor=(.5, -.05), ncol=5, fontsize=7, frameon=False)
    cooling = {(l["room"], l["floor"]): l for l in p["mep"]["hvac"]["rooms"]} if p["mep"] else {}
    for a, fl in zip(axes[1:], floors):
        for r in (r for r in p["rooms"] if r["floor"] == fl):
            a.add_patch(Rectangle((r["x"], r["y"]), r["w"], r["h"], fc="#ECECE8" if r["name"].startswith("Circ") else "#F7E9D2", ec="#333", lw=1.2))
            ac = cooling.get((r["name"], fl))
            a.text(r["x"] + r["w"] / 2, r["y"] + r["h"] / 2, f"{r['name']}\n{r['area_m2']} m²" + (f"\n{ac['units']} × {ac['unit_btu'] // 1000}k BTU" if ac else ""),
                   ha="center", va="center", fontsize=max(4.5, min(8, 60 * r["w"] / s["w"] * 1.1)))
        a.set_title(f"Floor {fl} - area blocking (concept)", fontsize=11)
    for a in axes:
        a.set_xlim(-1, s["w"] + 1); a.set_ylim(-1, s["h"] + 1); a.set_aspect("equal"); a.tick_params(labelsize=7)
    fig.text(.995, .002, CREDIT, ha="right", va="bottom", fontsize=6.5, color="#9C7A3C")
    fig.savefig(path, dpi=140, bbox_inches="tight")


def _safe(v):
    """Keep user text from being read as an Excel formula."""
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v


def write_xlsx(priced, path, title, project=None):
    wb = Workbook()
    head, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1B4D2E")
    warn = PatternFill("solid", fgColor="FFF2CC")
    ws = wb.active
    ws.title = "BOQ"
    ws.append([_safe(f"{COMPANY} | {title}" if COMPANY else title)]); ws["A1"].font = Font(bold=True, size=14, color="1B4D2E")
    cur = priced["currency"]
    ws.append([f"{priced['country']} | {cur} | basis: {', '.join(f'{k} {v}' for k, v in priced['basis'].items())} | priced items: {priced['items_priced']}"])
    ws.append([])
    ws.append(["Code", "Description", "الوصف", "Unit", "Qty", f"Rate low ({cur})", f"Rate high ({cur})", "Amount low", "Amount high", "Status", "Note"])
    for c in ws[4]:
        c.font, c.fill, c.alignment = head, fill, Alignment(wrap_text=True, vertical="center")
    first, sec = 5, None
    for l in priced["lines"]:
        if l["section"] != sec:
            sec = l["section"]
            ws.append([sec]); ws.cell(ws.max_row, 1).font = Font(bold=True, color="9C7A3C")
        ws.append([l["code"], l["description_en"], l["description_ar"], l["unit"], l["qty"], l["rate_low"], l["rate_high"], None, None, l["status"], _safe(l["note"])])
        r = ws.max_row
        if l["status"] == "priced":
            ws[f"H{r}"], ws[f"I{r}"] = f"=ROUND(E{r}*F{r},2)", f"=ROUND(E{r}*G{r},2)"
        elif l["status"] == "UNPRICED":
            for c in ws[r]:
                c.fill = warn
        ws[f"C{r}"].alignment = Alignment(horizontal="right", readingOrder=2, wrap_text=True, vertical="top")
        ws[f"B{r}"].alignment = Alignment(wrap_text=True, vertical="top")
    last = ws.max_row
    label = "Subtotal" if priced["complete"] else "Subtotal of PRICED items only"
    ws.append([label] + [None] * 6 + [f"=SUM(H{first}:H{last})", f"=SUM(I{first}:I{last})"])
    s = ws.max_row
    ws.append([f"VAT {priced['vat_pct']}%"] + [None] * 6 + [f"=ROUND(H{s}*{priced['vat_pct']}/100,2)", f"=ROUND(I{s}*{priced['vat_pct']}/100,2)"])
    ws.append(["Total" if priced["complete"] else "Total of PRICED items only"] + [None] * 6 + [f"=H{s}+H{s + 1}", f"=I{s}+I{s + 1}"])
    ws.append([]); ws.append([CREDIT]); ws.cell(ws.max_row, 1).font = Font(size=8, color="9C7A3C")
    for r in range(s, s + 3):
        for c in ws[r]:
            c.font = Font(bold=True)
    for row in ws.iter_rows(min_row=first, min_col=5, max_col=9):
        for c in row:
            c.number_format = "#,##0.00"
    for i, w in enumerate((22, 46, 42, 7, 11, 13, 13, 15, 15, 18, 30), 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    def sheet(name, cols, rows, widths):
        t = wb.create_sheet(name)
        t.append(cols)
        for c in t[1]:
            c.font, c.fill = head, fill
        for r in rows:
            t.append([_safe(v) for v in r])
        for i, w in enumerate(widths, 1):
            t.column_dimensions[get_column_letter(i)].width = w
    sheet("Rate sources", ["Code", "Origin", "Checked", "Source"], [[l["code"], l["origin"], l["checked"], l["source"]] for l in priced["lines"] if l["status"] == "priced"], (22, 18, 13, 80))
    if project and project["irrigation"]:
        irr = project["irrigation"]
        sheet("Irrigation valves", ["Valve", "Zone", "Type", "Flow m3/h", "Runtime min", "Pressure bar", "Zone loss m"],
              [[v["id"], v["zone"], v["kind"], v["flow_m3h"], v["runtime_min"], v["pressure_bar"], v["loss_m"]] for v in irr["valves"]], (9, 18, 11, 12, 13, 13, 13))
        sheet("Mainline", ["DN", "Length m", "Flow m3/h", "Velocity m/s"], [[m["dn"], round(m["length_m"], 2), m["flow_m3h"], m["velocity_ms"]] for m in irr["mains"]], (8, 12, 12, 14))
    if project and project["mep"]:
        m = project["mep"]
        sheet("Cooling loads", ["Room", "Floor", "Area m2", "Load W", "Load TR", "Units", "Nominal BTU/h each"],
              [[l["room"], l["floor"], l["area_m2"], l["load_w"], l["load_tr"], l["units"], l["unit_btu"]] for l in m["hvac"]["rooms"]], (24, 8, 11, 11, 10, 8, 20))
        sheet("Circuits", ["Board", "Circuit", "Load W", "Phase", "Current A", "Breaker A", "Wire mm2", "Length m", "Voltage drop %"],
              [[c["board"], c["circuit"], c["watts"], c["phase"], c["amps"], c["breaker_a"], c["wire_mm2"], c["length_m"], c["vd_pct"]] for c in m["electrical"]["circuits"]],
              (9, 32, 10, 8, 11, 11, 10, 10, 15))
        sheet("Feeders", ["Feeder", "Current A", "Breaker A", "Cable", "Length m", "Voltage drop %"],
              [[f["feeder"], f["amps"], f["breaker_a"], f["cable"], f["length_m"], f["vd_pct"]] for f in m["electrical"]["feeders"]], (18, 11, 11, 22, 10, 15))
    notes = [["Pricing", n] for n in priced["notes"]] + [["Unpriced", c] for c in priced["unpriced"]]
    if project:
        notes += [["Warning", w] for w in project["warnings"]] + [["Assumption", a] for a in project["assumptions"]]
        notes += [["Material", f"{k} = {v}"] for k, v in project["materials"].items()]
        if project["mep"]:
            notes += [["MEP setting", f"{k} = {v}"] for k, v in project["mep"]["settings"].items()]
        if project["irrigation"]:
            notes += [["Irrigation setting", f"{k} = {v}"] for k, v in project["irrigation"]["settings"].items()]
    sheet("Notes", ["Type", "Note"], notes, (14, 120))
    wb.save(path)
