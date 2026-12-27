"""Concept geometry: site, building envelope, room blocking and landscape zones. All rectangles, metres."""
from dataclasses import asdict, dataclass

EPS = 1e-6
ZONE_TYPES = ("lawn", "planting", "paving_stone", "paving_interlock", "artificial_grass")


@dataclass
class Rect:
    name: str
    type: str
    x: float
    y: float
    w: float
    h: float

    @property
    def area(self):
        return self.w * self.h

    def overlaps(self, o):
        return (self.x < o.x + o.w - EPS and o.x < self.x + self.w - EPS and
                self.y < o.y + o.h - EPS and o.y < self.y + self.h - EPS)

    def dict(self):
        return {k: round(v, 3) if isinstance(v, float) else v for k, v in asdict(self).items()} | {"area_m2": round(self.area, 2)}


def building_and_zones(site_w, site_d, setbacks, uses, zones):
    """setbacks/uses: dicts front/back/left/right. setbacks None means no building."""
    site = Rect("Site", "site", 0, 0, site_w, site_d)
    b = None
    if setbacks:
        f, k, l, r = (setbacks[s] for s in ("front", "back", "left", "right"))
        if l + r >= site_w or f + k >= site_d:
            raise ValueError("Setbacks leave no room for the building. Reduce setbacks or enlarge the site.")
        b = Rect("Building", "building", l, f, site_w - l - r, site_d - f - k)
    if zones:
        out = [Rect(z["name"], z["type"], z["x"], z["y"], z["w"], z["h"]) for z in zones]
    elif b:
        out = [Rect("Front", uses["front"], 0, 0, site_w, b.y), Rect("Back", uses["back"], 0, b.y + b.h, site_w, site_d - b.y - b.h),
               Rect("Left", uses["left"], 0, b.y, b.x, b.h), Rect("Right", uses["right"], b.x + b.w, b.y, site_w - b.x - b.w, b.h)]
        out = [z for z in out if z.area > EPS]
    else:
        out = [Rect("Entrance", "paving_stone", 0, 0, site_w, site_d * .2), Rect("Planting", "planting", 0, site_d * .2, site_w, site_d * .2),
               Rect("Lawn", "lawn", 0, site_d * .4, site_w, site_d * .6)]
    for i, z in enumerate(out):
        if z.type not in ZONE_TYPES:
            raise ValueError(f"Zone '{z.name}': type must be one of {', '.join(ZONE_TYPES)}")
        if z.x < -EPS or z.y < -EPS or z.x + z.w > site_w + EPS or z.y + z.h > site_d + EPS:
            raise ValueError(f"Zone '{z.name}' is outside the site")
        for o in ([b] if b else []) + out[:i]:
            if z.overlaps(o):
                raise ValueError(f"Zone '{z.name}' overlaps '{o.name}'")
    return site, b, out


def _worst(row, side):
    s = sum(a for _, a in row)
    return max(max(side * side * a / (s * s), s * s / (side * side * a)) for _, a in row)


def block_rooms(b, rooms):
    """Squarified area blocking per floor. Remaining area is reported as circulation/unassigned."""
    floors, warnings = {}, []
    for r in rooms:
        floors.setdefault(r["floor"], []).append(((r["name"], r["kind"]), r["area"]))
    result = []
    for fl, items in sorted(floors.items()):
        used = sum(a for _, a in items)
        if used > b.area + EPS:
            raise ValueError(f"Floor {fl}: rooms total {used:.1f} m2 but the footprint is {b.area:.1f} m2")
        spare = b.area - used
        if spare / b.area < .12:
            warnings.append(f"Floor {fl}: only {spare / b.area:.0%} left for walls, stairs and corridors (15-20% is typical)")
        if spare > .01:
            items = items + [(("Circulation / walls", "circulation"), spare)]
        items = sorted(items, key=lambda i: -i[1])
        x, y, w, h = b.x, b.y, b.w, b.h
        while items:
            side, row = min(w, h), [items[0]]
            while len(row) < len(items) and _worst(row + [items[len(row)]], side) <= _worst(row, side):
                row.append(items[len(row)])
            s = sum(a for _, a in row)
            t, pos = s / side, 0.0
            for (name, kind), a in row:
                ln = a / t
                rect = Rect(name, "room", x, y + pos, t, ln) if w >= h else Rect(name, "room", x + pos, y, ln, t)
                if max(rect.w / rect.h, rect.h / rect.w) > 2.5 and not name.startswith("Circ"):
                    warnings.append(f"Floor {fl}: '{name}' is long and narrow ({rect.w:.1f} x {rect.h:.1f} m)")
                result.append(rect.dict() | {"floor": fl, "kind": kind})
                pos += ln
            if w >= h:
                x, w = x + t, w - t
            else:
                y, h = y + t, h - t
            items = items[len(row):]
    return result, warnings
