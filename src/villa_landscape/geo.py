"""Place the plan on Google Maps / Earth as a KMZ."""
import math
import re
import zipfile
from xml.sax.saxutils import escape

# Fill, line (RRGGBB) and fill opacity. "map" is muted to sit with the pale default map; "satellite" is brighter with white edges.
THEMES = {
    "map": {"lawn": ("A8DAB5", "5BB974", .85), "planting": ("81C995", "34A853", .85), "artificial_grass": ("CEEAD6", "81C995", .85),
            "paving_stone": ("F1ECDD", "D3C8AC", .9), "paving_interlock": ("E8EAED", "BDC1C6", .9), "building": ("DADCE0", "80868B", .95),
            "site": ("FFFFFF", "5F6368", .0), "main": ("", "1A73E8", 1), "tree": "34A853", "valve": "F9AB00", "source": "D93025"},
    "satellite": {"lawn": ("7CFC8A", "FFFFFF", .45), "planting": ("1DB954", "FFFFFF", .5), "artificial_grass": ("C6FF8A", "FFFFFF", .45),
                  "paving_stone": ("FFE0A3", "FFFFFF", .5), "paving_interlock": ("E0E0E0", "FFFFFF", .5), "building": ("FFFFFF", "FFFFFF", .65),
                  "site": ("FFFFFF", "FFEB3B", .0), "main": ("", "00E5FF", 1), "tree": "00E676", "valve": "FFC400", "source": "FF5252"}}


def parse_link(link):
    """Coordinates from a full Google Maps link or 'lat, lon' text. The pin (!3d!4d) wins over the view centre (@)."""
    for pat in (r"!3d(-?\d+\.?\d*)!4d(-?\d+\.?\d*)", r"[?&](?:q|query|ll)=(-?\d+\.?\d*)(?:,|%2C)\s*(-?\d+\.?\d*)", r"@(-?\d+\.?\d*),(-?\d+\.?\d*)",
                r"^\s*(-?\d+\.\d+)\s*[,\s]\s*(-?\d+\.\d+)\s*$"):
        m = re.search(pat, link)
        if m:
            la, lo = float(m[1]), float(m[2])
            if abs(la) <= 85 and abs(lo) <= 180:
                return la, lo
    raise ValueError("No coordinates in this link. Short links (maps.app.goo.gl) hide them: open the link, then copy the full address or the coordinates.")


def projector(site, lat, lon, bearing):
    """Plan metres -> lon, lat. (lat, lon) is the site centre; bearing is the compass direction from front to back."""
    a, r = math.radians(bearing), 6371008.8
    cx, cy = site["w"] / 2, site["h"] / 2

    def f(x, y):
        x, y = x - cx, y - cy
        e, n = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        return lon + math.degrees(e / (r * math.cos(math.radians(lat)))), lat + math.degrees(n / r)
    return f


def _abgr(rgb, op):
    return f"{round(op * 255):02x}{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}".lower()


def write_kmz(p, path, lat, lon, bearing, theme):
    t, f = THEMES[theme], projector(p["site"], lat, lon, bearing)
    c = lambda pts: " ".join(f"{a:.8f},{b:.8f},0" for a, b in (f(*q) for q in pts))
    styles, body = [], []
    for k, v in t.items():
        if isinstance(v, tuple):
            fill, line, op = v
            styles.append(f'<Style id="{k}"><LineStyle><color>{_abgr(line, 1)}</color><width>{4 if k == "main" else 2}</width></LineStyle>'
                          + (f'<PolyStyle><color>{_abgr(fill, op)}</color><fill>{int(op > 0)}</fill></PolyStyle>' if fill else "") + "</Style>")
        else:
            styles.append(f'<Style id="{k}"><IconStyle><color>{_abgr(v, 1)}</color><scale>0.6</scale><Icon><href>https://maps.google.com/mapfiles/kml/paddle/wht-blank.png</href></Icon>'
                          '</IconStyle><LabelStyle><scale>0.7</scale></LabelStyle></Style>')

    def folder(name, marks):
        if marks:
            body.append(f"<Folder><name>{name}</name>{''.join(marks)}</Folder>")

    def poly(r, style, desc=""):
        x, y, w, h = r["x"], r["y"], r["w"], r["h"]
        return (f"<Placemark><name>{escape(r['name'])}</name><description>{escape(desc)}</description><styleUrl>#{style}</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>"
                f"{c([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)])}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    point = lambda n, xy, style, d="": f"<Placemark><name>{escape(n)}</name><description>{escape(d)}</description><styleUrl>#{style}</styleUrl><Point><coordinates>{c([xy])}</coordinates></Point></Placemark>"
    folder("Site and landscape", [poly(p["site"], "site", f"{p['site']['area_m2']} m2")] + [poly(z, z["type"], f"{z['type'].replace('_', ' ')}: {z['area_m2']} m2") for z in p["zones"]])
    if p["building"]:
        folder("Building", [poly(p["building"], "building", f"{p['building']['area_m2']} m2 x {p['building']['floors']} floors")])
    i = p["irrigation"]
    if i:
        folder("Irrigation", [f"<Placemark><name>DN{m['dn']}</name><description>{m['flow_m3h']} m3/h</description><styleUrl>#main</styleUrl><LineString><tessellate>1</tessellate><coordinates>"
                              f"{c([m['start'], m['end']])}</coordinates></LineString></Placemark>" for m in i["mains"]]
               + [point(v["id"], v["at"], "valve", f"{v['zone']}: {v['kind']}, {v['flow_m3h']} m3/h") for v in i["valves"]] + [point("Water source", i["source"], "source")])
        folder("Trees", [point("Tree", h[:2], "tree") for v in i["valves"] if v["kind"] == "bubbler" for h in v["heads"]])
    kml = (f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>{escape(p["name"])}</name>'
           f"{''.join(styles)}{''.join(body)}</Document></kml>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml", kml)
