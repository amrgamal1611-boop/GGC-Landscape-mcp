"""Original CAD symbol library and a list of irrigation product families. All symbols are drawn here by code, in metres."""
import json
import math
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.math import Vec2

from . import blocks

PRODUCTS = json.loads((Path(__file__).parent / "irrigation_products.json").read_text("utf-8"))
PLANTING = {"VL_TREE": "شجرة", "VL_TREE_STAKED": "شجرة بوتد", "VL_CONIFER": "شجرة مخروطية", "VL_PALM": "نخلة", "VL_SHRUB": "شجيرة", "VL_HEDGE": "سياج نباتي 1 م",
            "VL_GROUNDCOVER": "مغطيات تربة", "VL_GRASS_CLUMP": "نجيليات زينة", "VL_SUCCULENT": "عصاريات", "VL_CLIMBER": "متسلقات"}
IRRIGATION = {"VL_SPRAY": "رشاش سبراي 360", "VL_SPRAY_H": "رشاش سبراي 180", "VL_SPRAY_Q": "رشاش سبراي 90", "VL_ROTARY": "رشاش بنوزل دوّار", "VL_ROTOR": "رشاش روتور",
              "VL_BUBBLER": "ببلر", "VL_DRIPPER": "نقاط", "VL_DRIP_KIT": "طقم تنقيط: محبس وفلتر ومنظم", "VL_VALVE": "محبس كهربائي", "VL_GATE_VALVE": "محبس بوابة يدوي",
              "VL_CHECK_VALVE": "محبس عدم رجوع", "VL_PRV": "محبس تخفيض ضغط", "VL_AIR_VALVE": "محبس هواء", "VL_FLUSH_VALVE": "محبس غسيل", "VL_QUICK_COUPLER": "محبس سريع",
              "VL_BACKFLOW": "مانع ارتداد", "VL_FILTER": "فلتر", "VL_CONTROLLER": "كنترولر", "VL_NODE": "كنترولر بطارية", "VL_DECODER": "ديكودر", "VL_RAIN_SENSOR": "حساس مطر",
              "VL_FLOW_SENSOR": "حساس تدفق", "VL_METER": "عداد مياه", "VL_SOURCE": "مضخة", "VL_PUMP_DUPLEX": "مضختان: عاملة واحتياطية", "VL_TANK": "خزان", "VL_VALVE_BOX": "غرفة محبس", "VL_END_CAP": "نهاية خط"}


def _rect(b, w, h, x=0, y=0):
    b.add_lwpolyline([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], close=True)


def _bow(b, s=.25):
    b.add_lwpolyline([(-s, -s * .6), (s, s * .6), (s, -s * .6), (-s, s * .6)], close=True)


def _dot(b, r, x=0, y=0):
    b.add_hatch(color=256).paths.add_edge_path().add_arc((x, y), r, 0, 360)


def _tag(b, t, h=.16, y=0):
    b.add_text(t, height=h).set_placement((0, y), align=TextEntityAlignment.MIDDLE_CENTER)


def _wave(b, r, n, d):
    b.add_lwpolyline([tuple(Vec2.from_deg_angle(360 * i / (n * 8), r * (1 + d * math.sin(i * math.pi / 4)))) for i in range(n * 8)], close=True)


def _draw(b, n):
    ray = Vec2.from_deg_angle
    if n == "VL_TREE_STAKED":
        _wave(b, 1, 12, .06); _dot(b, .06)
        for a in (90, 210, 330):
            b.add_line((0, 0), ray(a) * .45); b.add_circle(ray(a) * .5, .05)
    elif n == "VL_CONIFER":
        b.add_lwpolyline([tuple(ray(i * 11.25) * (1 if i % 2 else .78)) for i in range(32)], close=True)
        [b.add_line((0, 0), ray(i * 22.5 + 11.25) * .95) for i in range(16)]
    elif n == "VL_PALM":
        _dot(b, .08)
        for i in range(12):
            a = i * 30
            b.add_line((0, 0), ray(a))
            for t in (.4, .6, .8):
                for s in (-1, 1):
                    b.add_line(ray(a) * t, ray(a) * (t + .12) + ray(a + 90 * s) * (.16 * (1.15 - t)))
    elif n == "VL_SHRUB":
        _wave(b, .5, 8, .12); _dot(b, .04)
    elif n == "VL_HEDGE":
        _rect(b, 1, .5); [b.add_circle((x, 0), .12) for x in (-.33, 0, .33)]
    elif n == "VL_GROUNDCOVER":
        _wave(b, .2, 5, .2)
    elif n == "VL_GRASS_CLUMP":
        [b.add_line((0, 0), ray(i * 20) * (.3 if i % 2 else .2)) for i in range(18)]
    elif n == "VL_SUCCULENT":
        for i in range(8):
            b.add_lwpolyline([(0, 0), tuple(ray(i * 45 - 14) * .15), tuple(ray(i * 45) * .28), tuple(ray(i * 45 + 14) * .15)], close=True)
    elif n == "VL_CLIMBER":
        b.add_line((-.5, 0), (.5, 0)); [b.add_circle((x, .1), .1) for x in (-.4, -.2, 0, .2, .4)]
    elif n == "VL_ROTARY":
        b.add_circle((0, 0), .15); [b.add_line(ray(a) * .15, ray(a + 25) * .27) for a in range(0, 360, 60)]
    elif n == "VL_BUBBLER":
        b.add_circle((0, 0), .12); _dot(b, .05)
    elif n == "VL_DRIPPER":
        _dot(b, .05)
    elif n == "VL_DRIP_KIT":
        _rect(b, .7, .36); _tag(b, "DK")
    elif n == "VL_GATE_VALVE":
        _bow(b); b.add_line((0, 0), (0, .25)); b.add_line((-.1, .25), (.1, .25))
    elif n == "VL_CHECK_VALVE":
        b.add_line((-.2, -.15), (-.2, .15)); b.add_lwpolyline([(-.2, .15), (.2, 0), (-.2, -.15)]); b.add_line((.2, -.15), (.2, .15))
    elif n == "VL_PRV":
        _bow(b); b.add_line((0, 0), (0, .2)); _rect(b, .2, .14, 0, .27)
    elif n in ("VL_AIR_VALVE", "VL_FLUSH_VALVE", "VL_QUICK_COUPLER", "VL_FLOW_SENSOR", "VL_METER", "VL_RAIN_SENSOR", "VL_DECODER"):
        b.add_circle((0, 0), .2)
        _tag(b, {"VL_AIR_VALVE": "AR", "VL_FLUSH_VALVE": "FV", "VL_QUICK_COUPLER": "QC", "VL_FLOW_SENSOR": "FS", "VL_METER": "M", "VL_RAIN_SENSOR": "RS", "VL_DECODER": "D"}[n], .14)
    elif n == "VL_BACKFLOW":
        _rect(b, .8, .36); b.add_lwpolyline([(-.3, .12), (-.02, 0), (-.3, -.12)], close=True); b.add_lwpolyline([(.04, .12), (.32, 0), (.04, -.12)], close=True)
    elif n == "VL_FILTER":
        _rect(b, .5, .36); b.add_line((-.25, -.18), (.25, .18))
    elif n == "VL_NODE":
        b.add_circle((0, 0), .22); b.add_line((-.08, -.1), (-.08, .1)); b.add_line((.03, -.05), (.03, .05)); b.add_line((-.22, 0), (-.08, 0)); b.add_line((.03, 0), (.22, 0))
    elif n == "VL_PUMP_DUPLEX":
        _rect(b, 1.8, .9)
        for x in (-.45, .45):
            b.add_circle((x, 0), .32); b.add_lwpolyline([(x - .18, -.24), (x + .32, 0), (x - .18, .24)], close=True)
    elif n == "VL_TANK":
        _rect(b, 2, 1.2); b.add_line((-1, -.6), (1, .6)); b.add_line((-1, .6), (1, -.6))
    elif n == "VL_VALVE_BOX":
        _rect(b, .6, .45); _rect(b, .52, .37)
    elif n == "VL_END_CAP":
        b.add_line((0, -.12), (0, .12)); b.add_line((-.2, 0), (0, 0))


def write(path):
    """A DXF with every block and a labelled sheet of them. Returns the block names."""
    d = ezdxf.new("R2018", setup=True)
    d.header["$INSUNITS"] = 6
    d.styles.add("VL", font="arial.ttf")
    for n, c in (("VL-PLANTING", 94), ("VL-IRRIGATION", 5), ("VL-TEXT", 7)):
        d.layers.add(n, color=c)
    blocks.install(d)
    ms = d.modelspace()
    names = {**PLANTING, **IRRIGATION}
    for n in names:
        if n not in d.blocks:
            _draw(d.blocks.new(n), n)
    y = 0
    for title, group, layer in (("PLANTING", PLANTING, "VL-PLANTING"), ("IRRIGATION", IRRIGATION, "VL-IRRIGATION")):
        ms.add_text(title, height=.5, dxfattribs={"layer": "VL-TEXT", "style": "VL"}).set_placement((0, y))
        for i, (n, ar) in enumerate(group.items()):
            px, py = 1.5 + i % 6 * 4.5, y - 2 - i // 6 * 3.6
            ms.add_blockref(n, (px, py), dxfattribs={"layer": layer})
            for t, dy in ((n, -1.45), (ar, -1.8)):
                ms.add_text(t, height=.22, dxfattribs={"layer": "VL-TEXT", "style": "VL"}).set_placement((px, py + dy), align=TextEntityAlignment.MIDDLE_CENTER)
        y -= 3 + math.ceil(len(group) / 6) * 3.6
    d.saveas(path)
    return names


def products(brand=None, kind=None):
    rows = [r for r in PRODUCTS["products"] if (not brand or r["brand"].lower() == brand.lower()) and (not kind or r["kind"] == kind)]
    return dict(products=rows, note=PRODUCTS["note"], sources=PRODUCTS["sources"])
