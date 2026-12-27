"""Material choices and finishing quantities taken from the room rectangles."""
GRADES = ("economy", "standard", "luxury")
# key: (English question, Arabic question, {option: item code}, default per grade)
CHOICES = {
    "floor_main": ("Floor of majlis, living and dining", "أرضيات المجالس والصالات والطعام",
                   {"ceramic": "TILE_CERAMIC", "porcelain": "TILE_PORCELAIN", "marble": "MARBLE", "parquet": "PARQUET"}, ("ceramic", "porcelain", "marble")),
    "floor_bedrooms": ("Floor of bedrooms and other dry rooms", "أرضيات غرف النوم وباقي الغرف",
                       {"ceramic": "TILE_CERAMIC", "porcelain": "TILE_PORCELAIN", "marble": "MARBLE", "parquet": "PARQUET"}, ("ceramic", "porcelain", "parquet")),
    "wet_areas": ("Floor and walls of bathrooms and kitchen", "أرضيات وجدران الحمامات والمطبخ",
                  {"ceramic": "TILE_CERAMIC", "porcelain": "TILE_PORCELAIN", "marble": "MARBLE"}, ("ceramic", "porcelain", "marble")),
    "walls": ("Walls of dry rooms", "جدران الغرف", {"paint": "PAINT_INTERIOR", "wallpaper": "WALLPAPER"}, ("paint", "paint", "paint")),
    "ceilings": ("Ceilings", "الأسقف", {"paint": "PAINT_INTERIOR", "gypsum_flat": "GYPSUM_FLAT", "gypsum_decor": "GYPSUM_DECOR"},
                 ("paint", "gypsum_flat", "gypsum_decor")),
    "facade": ("Facade", "الواجهات", {"paint": "FACADE_PAINT", "stone": "FACADE_STONE", "porcelain": "FACADE_PORCELAIN"}, ("paint", "paint", "stone")),
    "windows": ("Windows", "النوافذ", {"upvc": "WINDOW_UPVC", "aluminium": "WINDOW_ALUMINIUM"}, ("upvc", "aluminium", "aluminium")),
    "doors": ("Interior doors", "الأبواب الداخلية", {"wpc": "DOOR_WPC", "veneer": "DOOR_VENEER", "solid": "DOOR_SOLID"}, ("wpc", "veneer", "solid")),
    "ac": ("Air conditioning", "نظام التكييف", {"split": "AC_SPLIT_*", "ducted": "AC_DUCTED_TR"}, ("split", "split", "ducted")),
}
MAIN = {"majlis", "living", "dining", "cinema"}


def resolve(grade, chosen):
    out = {}
    bad = set(chosen) - set(CHOICES)
    if bad:
        raise ValueError(f"Unknown material keys: {', '.join(sorted(bad))}. Valid: {', '.join(CHOICES)}")
    for k, (_, _, options, defaults) in CHOICES.items():
        v = chosen.get(k, defaults[GRADES.index(grade)])
        if v not in options:
            raise ValueError(f"{k}: '{v}' is not an option. Choose from {', '.join(options)}")
        out[k] = v
    return out


def exposed(room, b):
    """Length of the room edge on the building perimeter."""
    e = 1e-3
    n = 0.0
    n += room["h"] * (abs(room["x"] - b["x"]) < e) + room["h"] * (abs(room["x"] + room["w"] - b["x"] - b["w"]) < e)
    n += room["w"] * (abs(room["y"] - b["y"]) < e) + room["w"] * (abs(room["y"] + room["h"] - b["y"] - b["h"]) < e)
    return n


def quantities(rooms, b, materials, h, wwr, grade):
    q = {}

    def add(code, v):
        q[code] = q.get(code, 0) + v
    code = lambda key: CHOICES[key][2][materials[key]]
    add("SHELL", b["built_up_area_m2"])
    add("BUILDING_LUXURY" if grade == "luxury" else "BUILDING_VILLA", b["built_up_area_m2"])
    facade = 0.0
    for r in rooms:
        area, per, ext = r["area_m2"], 2 * (r["w"] + r["h"]), exposed(r, b)
        glass = ext * h * wwr if r["kind"] not in ("store", "garage") else 0
        doors = 0 if r["kind"] == "circulation" else 1
        wall = max(per * h - glass - 2.0 * doors, 0)
        facade += ext * h - glass
        add(code("windows"), glass)
        add(code("doors"), doors)
        if r["kind"] in ("bathroom", "wc", "kitchen", "laundry"):
            add(code("wet_areas"), area + wall)
            add("WATERPROOF_WET", area + per * .3)
        elif r["kind"] == "garage":
            add("TILE_CERAMIC", area); add("PAINT_INTERIOR", wall)
        else:
            add(code("floor_main" if r["kind"] in MAIN else "floor_bedrooms"), area)
            add(code("walls"), wall)
            add("SKIRTING", per - .9 * doors)
        add(code("ceilings"), area)
        if r["kind"] == "kitchen":
            add("KITCHEN_CABINETS", 1)
    add(code("facade"), facade)
    add("DOOR_MAIN", 1)
    add("ROOF_INSULATION", b["area_m2"])
    return {k: round(v, 2) for k, v in q.items() if v > 0}
