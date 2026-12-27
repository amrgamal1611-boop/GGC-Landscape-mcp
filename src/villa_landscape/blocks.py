"""CAD symbols: simple built-in blocks, replaced by same-named blocks from the user's own DXF library."""
import os
from pathlib import Path

import ezdxf
from ezdxf.addons import Importer

NAMES = {"VL_TREE": "tree, 1 m canopy radius", "VL_SPRAY": "spray head", "VL_SPRAY_H": "half-circle spray, spraying +Y",
         "VL_SPRAY_Q": "quarter-circle spray, spraying +X+Y", "VL_ROTOR": "rotor head", "VL_CONTROLLER": "irrigation controller", "VL_VALVE": "irrigation valve",
         "VL_SOURCE": "pump / tank", "VL_AC": "indoor AC unit", "VL_DB": "distribution board",
         "VL_BED": "double bed", "VL_SOFA": "sofa set", "VL_DINING": "dining table", "VL_WC": "WC", "VL_BASIN": "wash basin",
         "VL_SINK": "kitchen sink", "VL_COOKER": "cooker", "VL_WASHER": "washing machine", "VL_CAR": "car, long axis Y"}
# Plan size (m) of each furniture symbol; library blocks should be close to this and centred on their origin.
SIZE = {"VL_BED": (1.8, 2.1), "VL_SOFA": (3.8, 2.1), "VL_DINING": (2.4, 1.6), "VL_WC": (.75, .5), "VL_BASIN": (.5, .4), "VL_SINK": (1.4, .45),
        "VL_COOKER": (.6, .6), "VL_WASHER": (.6, .6), "VL_CAR": (1.9, 4.4)}


def _builtin(doc, name):
    b = doc.blocks.new(name)
    if name == "VL_TREE":
        b.add_circle((0, 0), 1)
        b.add_circle((0, 0), .08)
        for a in range(0, 360, 45):
            v = ezdxf.math.Vec2.from_deg_angle(a)
            b.add_line(v * .25, v * .9)
    elif name in SIZE:
        w, h = SIZE[name]
        b.add_lwpolyline([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], close=True)
        b.add_line((-w / 2, h / 4), (w / 2, h / 4))
    elif name in ("VL_SPRAY", "VL_SPRAY_H", "VL_SPRAY_Q", "VL_ROTOR"):
        b.add_circle((0, 0), .15)
        b.add_line((0 if name == "VL_SPRAY_Q" else -.15, 0), (.15, 0))
        b.add_line((0, 0 if name in ("VL_SPRAY_H", "VL_SPRAY_Q") else -.15), (0, .15))
        if name == "VL_ROTOR":
            b.add_circle((0, 0), .08)
    elif name == "VL_CONTROLLER":
        b.add_lwpolyline([(-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3)], close=True); b.add_line((-.3, -.3), (.3, .3))
    elif name == "VL_VALVE":
        b.add_lwpolyline([(-.25, -.15), (.25, .15), (.25, -.15), (-.25, .15)], close=True)
        b.add_line((0, 0), (0, .25)); b.add_circle((0, .32), .07)
    elif name == "VL_SOURCE":
        b.add_circle((0, 0), .35); b.add_lwpolyline([(-.2, -.25), (.35, 0), (-.2, .25)], close=True)
    elif name == "VL_AC":
        b.add_lwpolyline([(-.5, -.12), (.5, -.12), (.5, .12), (-.5, .12)], close=True); b.add_line((-.4, -.04), (.4, -.04))
    elif name == "VL_DB":
        b.add_lwpolyline([(-.3, -.1), (.3, -.1), (.3, .1), (-.3, .1)], close=True); b.add_line((-.3, -.1), (.3, .1))


def install(doc):
    """Returns {name: scale}. VILLA_MCP_BLOCKS points to a DXF holding blocks named as in NAMES."""
    scale, path = {n: 1.0 for n in NAMES}, os.environ.get("VILLA_MCP_BLOCKS")
    if path:
        f = Path(path).expanduser()
        if not f.is_file():
            raise ValueError(f"Block library not found: {f}")
        lib = ezdxf.readfile(f)
        found = [n for n in NAMES if n in lib.blocks]
        if not found:
            raise ValueError(f"The block library has none of: {', '.join(NAMES)}")
        unit = {4: .001, 5: .01, 6: 1.0}.get(lib.header.get("$INSUNITS", 6), 1.0)
        imp = Importer(lib, doc)
        for n in found:
            imp.import_block(n, rename=False)
            scale[n] = unit
        imp.finalize()
    for n in NAMES:
        if n not in doc.blocks:
            _builtin(doc, n)
    return scale
