"""Scripts for OmniBridge (github.com/ayoubmep/omnibridge-mcp), run with its cad_modify tool."""
import json


def _segments(rooms):
    """Wall centre lines without duplicates: merge overlapping collinear room edges."""
    lines = {}
    for r in rooms:
        x0, y0, x1, y1 = r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]
        for axis, pos, a, b in (("h", y0, x0, x1), ("h", y1, x0, x1), ("v", x0, y0, y1), ("v", x1, y0, y1)):
            lines.setdefault((axis, round(pos, 2)), []).append((round(a, 2), round(b, 2)))
    out = []
    for (axis, pos), spans in sorted(lines.items()):
        spans.sort()
        cur = list(spans[0])
        for a, b in spans[1:]:
            if a <= cur[1] + .02:
                cur[1] = max(cur[1], b)
            else:
                out.append((axis, pos, *cur)); cur = [a, b]
        out.append((axis, pos, *cur))
    return [[a, pos, b, pos] if ax == "h" else [pos, a, pos, b] for ax, pos, a, b in out if b - a > .1]


def autocad(dxf):
    return f"""# Opens the generated DXF as its own drawing; the current drawing is not touched.
d = acad.Documents.Open({json.dumps(str(dxf))})
acad.ZoomExtents()
result = {{"file": d.FullName, "entities": d.ModelSpace.Count}}
"""


def sketchup(p, h):
    zones = [[z["name"], z["type"], z["x"], z["y"], z["w"], z["h"]] for z in p["zones"]]
    rooms = [[r["name"], r["floor"], r["x"], r["y"], r["w"], r["h"]] for r in p["rooms"]]
    trees = [x[:2] for v in (p["irrigation"] or {"valves": []})["valves"] if v["kind"] == "bubbler" for x in v["heads"]]
    d = json.dumps(json.dumps(dict(zones=zones, rooms=rooms, trees=trees, h=h), ensure_ascii=True)).replace("#", "\\#")
    return f"""require 'json'
d = JSON.parse({d})
model = Sketchup.active_model
root = model.entities.add_group
root.name = 'Villa concept'
colors = {{ 'lawn' => [128, 178, 98], 'planting' => [78, 130, 74], 'artificial_grass' => [170, 200, 120], 'paving_stone' => [214, 200, 172], 'paving_interlock' => [190, 184, 176] }}
box = lambda do |name, x, y, z, w, l, t, rgb|
  g = root.entities.add_group
  f = g.entities.add_face([x.m, y.m, z.m], [(x + w).m, y.m, z.m], [(x + w).m, (y + l).m, z.m], [x.m, (y + l).m, z.m])
  f.reverse! if f.normal.z < 0
  f.pushpull(t.m)
  g.name = name
  g.material = Sketchup::Color.new(*rgb)
end
d['zones'].each {{ |n, t, x, y, w, l| box.call(n, x, y, 0, w, l, 0.05, colors[t]) }}
d['rooms'].each {{ |n, fl, x, y, w, l| box.call(n, x + 0.05, y + 0.05, fl * d['h'], w - 0.1, l - 0.1, d['h'] - 0.1, [240, 234, 222]) }}
d['trees'].each {{ |x, y| box.call('Tree', x - 0.15, y - 0.15, 0.05, 0.3, 0.3, 3.0, [96, 70, 48]) }}
model.active_view.zoom_extents
{{ 'zones' => d['zones'].size, 'rooms' => d['rooms'].size, 'trees' => d['trees'].size }}
"""


def revit(p, h):
    floors = sorted({r["floor"] for r in p["rooms"]})
    data = dict(h=h, walls=[[f, *s] for f in floors for s in _segments([r for r in p["rooms"] if r["floor"] == f])])
    return f"""import json
d = json.loads({json.dumps(json.dumps(data))})
m = lambda v: float(v) / 0.3048
levels = {{}}
for f in sorted(set(w[0] for w in d["walls"])):
    lv = DB.Level.Create(doc, m(f * d["h"]))
    levels[f] = lv
n = 0
for f, x0, y0, x1, y1 in d["walls"]:
    line = DB.Line.CreateBound(DB.XYZ(m(x0), m(y0), 0), DB.XYZ(m(x1), m(y1), 0))
    wall = DB.Wall.Create(doc, line, levels[f].Id, False)
    wall.get_Parameter(DB.BuiltInParameter.WALL_USER_HEIGHT_PARAM).Set(m(d["h"]))
    n += 1
result = {{"levels": len(levels), "walls": n}}
"""
