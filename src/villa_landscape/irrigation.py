"""Irrigation concept: head layout, valve zones, shifts, rectilinear main routing and Hazen-Williams hydraulics."""
import heapq
import math

from .catalogue import PIPE_DN

BAR_M = 10.197
C_PE = 145

DEFAULTS = dict(
    max_valve_flow_m3h=5.0, watering_window_h=8.0, vmax_ms=1.5, minor_loss_pct=10.0,
    spray_precip_mm_h=40.0, spray_max_spacing_m=4.6, spray_pressure_bar=2.1,
    rotor_precip_mm_h=15.0, rotor_max_spacing_m=10.7, rotor_pressure_bar=3.0,
    drip_row_m=0.4, drip_emitter_spacing_m=0.3, drip_emitter_lph=2.0, drip_pressure_bar=1.5, drip_max_run_m=60.0,
    bubbler_lph=60.0, bubblers_per_tree=2, bubbler_pressure_bar=1.5, tree_canopy_m=3.0,
    kc_lawn=0.8, kc_planting=0.5, kc_tree=0.5, eff_spray=0.70, eff_rotor=0.75, eff_drip=0.90,
    valve_loss_bar=0.3, filter_loss_bar=0.5, static_lift_m=2.0, head_safety_pct=10.0, pump_eff=0.60, storage_days=1.0)


def pe_id(dn):
    """Nominal internal diameter (mm) of PE100 SDR17 (PN10) pipe; check against the supplier datasheet."""
    return dn - 2 * max(dn / 17, 2.0)


def hw_loss(q_m3h, id_mm, length, c=C_PE):
    if q_m3h <= 0 or length <= 0:
        return 0.0
    return 10.67 * length * (q_m3h / 3600) ** 1.852 / (c ** 1.852 * (id_mm / 1000) ** 4.87)


def velocity(q_m3h, id_mm):
    return q_m3h / 3600 / (math.pi * (id_mm / 1000) ** 2 / 4)


def christiansen(n, m=1.852):
    return 1.0 if n <= 1 else 1 / (m + 1) + 1 / (2 * n) + math.sqrt(m - 1) / (6 * n * n)


def pick_dn(q_m3h, vmax, start=0):
    for dn in PIPE_DN[start:]:
        if velocity(q_m3h, pe_id(dn)) <= vmax:
            return dn
    raise ValueError(f"No pipe up to DN{PIPE_DN[-1]} carries {q_m3h:.1f} m3/h at {vmax} m/s")


def _bigger(dn):
    i = PIPE_DN.index(dn)
    return PIPE_DN[min(i + 1, len(PIPE_DN) - 1)]


def _size_zone(st, q_total, manifold_len, n_lat, lat_len, lat_out, lat_q, limit_m, drip=False):
    """Size manifold and laterals; enlarge the worse one until zone loss is within the limit."""
    md = pick_dn(q_total, st["vmax_ms"])
    ld = None if drip else pick_dn(lat_q, st["vmax_ms"])
    k = 1 + st["minor_loss_pct"] / 100
    while True:
        a = hw_loss(q_total, pe_id(md), manifold_len) * christiansen(n_lat) * k
        # 16 mm dripline, 13.6 mm bore
        b = (hw_loss(lat_q, 13.6, lat_len, 140) if drip else hw_loss(lat_q, pe_id(ld), lat_len)) * christiansen(lat_out) * k
        if a + b <= limit_m:
            return md, ld, a + b, True
        if not drip and b >= a and ld != PIPE_DN[-1]:
            ld = _bigger(ld)
        elif md != PIPE_DN[-1] and a > .01:
            md = _bigger(md)
        else:
            return md, ld, a + b, False


def _lawn_valves(z, st, eto, warn):
    rotor = min(z.w, z.h) > 2 * st["spray_max_spacing_m"]
    kind = "rotor" if rotor else "spray"
    s_max, pr, bar = st[f"{kind}_max_spacing_m"], st[f"{kind}_precip_mm_h"], st[f"{kind}_pressure_bar"]
    along_x = z.w >= z.h
    lng, sht = (z.w, z.h) if along_x else (z.h, z.w)
    nl, ns = math.ceil(lng / s_max - 1e-9) + 1, math.ceil(sht / s_max - 1e-9) + 1
    sl, ss = lng / (nl - 1), sht / (ns - 1)
    if max(sl, ss) > 1.6 * min(sl, ss):
        warn.append(f"{z.name}: head spacing {sl:.1f} x {ss:.1f} m is uneven; adjust nozzles or shape")
    units = []  # one lateral each: list of heads (x, y, m3/h)
    for i in range(nl):
        col, q = [], 0.0
        for j in range(ns):
            share = (.5 if i in (0, nl - 1) else 1) * (.5 if j in (0, ns - 1) else 1)
            f = pr * sl * ss * share / 1000
            if f > st["max_valve_flow_m3h"]:
                raise ValueError(f"{z.name}: one head needs {f:.1f} m3/h. Increase max_valve_flow_m3h.")
            if q + f > st["max_valve_flow_m3h"]:
                units.append((i, col, q)); col, q = [], 0.0
            a, b = i * sl, j * ss
            col.append((z.x + a, z.y + b, f) if along_x else (z.x + b, z.y + a, f)); q += f
        units.append((i, col, q))
    groups, cur, cq = [], [], 0.0
    for u in units:
        if cur and cq + u[2] > st["max_valve_flow_m3h"] + 1e-9:
            groups.append(cur); cur, cq = [], 0.0
        cur.append(u); cq += u[2]
    groups.append(cur)
    run = eto * st["kc_lawn"] / st[f"eff_{kind}"] / pr * 60
    out = []
    for g in groups:
        q = sum(u[2] for u in g)
        long_u = max(g, key=lambda u: len(u[1]))
        lat_len = (len(long_u[1]) - 1) * ss
        man = (g[-1][0] - g[0][0]) * sl
        md, ld, loss, ok = _size_zone(st, q, man, len(g), lat_len, len(long_u[1]), max(u[2] for u in g), .2 * bar * BAR_M)
        if not ok:
            warn.append(f"{z.name}: zone pressure loss exceeds 20% of operating pressure; lower max_valve_flow_m3h")
        heads = [h for u in g for h in u[1]]
        pipes = {}
        for dn, ln in ((md, man), (ld, sum((len(u[1]) - 1) * ss for u in g))):
            if ln > 0:
                pipes[dn] = pipes.get(dn, 0) + ln
        out.append(dict(zone=z.name, kind=kind, flow_m3h=q, runtime_min=run, pressure_bar=bar, loss_m=loss, pipes=pipes,
                        heads=heads, dripline_m=0.0, laterals=[[u[1][0][:2], u[1][-1][:2]] for u in g if len(u[1]) > 1]))
    return out


def _drip_valves(z, st, eto, warn):
    pr = st["drip_emitter_lph"] / (st["drip_row_m"] * st["drip_emitter_spacing_m"])
    total = pr * z.area / 1000
    n = max(1, math.ceil(total / st["max_valve_flow_m3h"] - 1e-9))
    along_x = z.w >= z.h
    lng, sht = (z.w, z.h) if along_x else (z.h, z.w)
    seg = lng / n
    rows = max(1, round(seg / st["drip_row_m"]))
    if sht > st["drip_max_run_m"]:
        warn.append(f"{z.name}: dripline run {sht:.0f} m is over {st['drip_max_run_m']:.0f} m; feed from the middle")
    q = total / n
    emitters = max(1, round(sht / st["drip_emitter_spacing_m"]))
    md, _, loss, ok = _size_zone(st, q, seg, rows, sht, emitters, q / rows, .2 * st["drip_pressure_bar"] * BAR_M, drip=True)
    if not ok:
        warn.append(f"{z.name}: drip zone loss is over 20%; confirm pressure-compensating range")
    out = []
    for i in range(n):
        a, b = i * seg, (i + 1) * seg
        ends = ([(z.x + a, z.y), (z.x + b, z.y)] if along_x else [(z.x, z.y + a), (z.x, z.y + b)])
        out.append(dict(zone=z.name, kind="drip", flow_m3h=q, runtime_min=eto * st["kc_planting"] / st["eff_drip"] / pr * 60,
                        pressure_bar=st["drip_pressure_bar"], loss_m=loss, pipes={md: 2 * seg},  # supply + flush header
                        heads=[], dripline_m=sht * rows, laterals=[ends]))
    return out


def _tree_valves(z, count, st, eto, warn):
    along_x = z.w >= z.h
    lng = max(z.w, z.h)
    sp = lng / count
    if sp < 2.0:
        warn.append(f"{z.name}: trees are {sp:.1f} m apart; reduce the count or check species")
    pts = [((z.x + sp * (i + .5), z.y + z.h / 2) if along_x else (z.x + z.w / 2, z.y + sp * (i + .5))) for i in range(count)]
    qt = st["bubbler_lph"] * st["bubblers_per_tree"] / 1000
    per = max(1, int(st["max_valve_flow_m3h"] / qt + 1e-9))
    litres = eto * st["kc_tree"] * math.pi * st["tree_canopy_m"] ** 2 / 4 / st["eff_drip"]
    out = []
    for i in range(0, count, per):
        g = pts[i:i + per]
        ln = max(sp * (len(g) - 1), 0)
        q = qt * len(g)
        _, dn, loss, ok = _size_zone(st, q, 0, 1, ln, len(g), q, .2 * st["bubbler_pressure_bar"] * BAR_M)
        if not ok:
            warn.append(f"{z.name}: tree lateral loss is over 20%")
        out.append(dict(zone=z.name, kind="bubbler", flow_m3h=q, runtime_min=litres / (qt * 1000) * 60,
                        pressure_bar=st["bubbler_pressure_bar"], loss_m=loss, pipes={dn: ln} if ln else {},
                        heads=[(x, y, qt) for x, y in g], dripline_m=0.0, laterals=[[g[0], g[-1]]] if ln else []))
    return out


def _route(source, targets, site, b):
    """Grow a tree over a rectilinear grid, never through the building. Returns parent map child -> parent."""
    xs = {0, site.w, source[0], *(t[0] for t in targets)} | ({b.x, b.x + b.w} if b else set())
    ys = {0, site.h, source[1], *(t[1] for t in targets)} | ({b.y, b.y + b.h} if b else set())
    xs, ys = sorted(xs), sorted(ys)
    xi, yi = {v: i for i, v in enumerate(xs)}, {v: i for i, v in enumerate(ys)}

    def blocked(p, q):
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        return b and b.x + 1e-6 < mx < b.x + b.w - 1e-6 and b.y + 1e-6 < my < b.y + b.h - 1e-6

    def neighbours(p):
        i, j = xi[p[0]], yi[p[1]]
        for a, c in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if 0 <= a < len(xs) and 0 <= c < len(ys):
                q = (xs[a], ys[c])
                if not blocked(p, q):
                    yield q, abs(p[0] - q[0]) + abs(p[1] - q[1])

    parent = {source: None}
    for t in sorted(set(targets), key=lambda t: abs(t[0] - source[0]) + abs(t[1] - source[1])):
        if t in parent:
            continue
        dist = {p: 0.0 for p in parent}
        prev, heap = {}, [(0.0, p) for p in parent]
        heapq.heapify(heap)
        while heap:
            d, p = heapq.heappop(heap)
            if p == t:
                break
            if d > dist[p]:
                continue
            for q, w in neighbours(p):
                if d + w < dist.get(q, math.inf) - 1e-9:
                    dist[q], prev[q] = d + w, p
                    heapq.heappush(heap, (d + w, q))
        if t not in dist:
            raise ValueError("Mainline cannot reach a valve; move the water source outside the building")
        p = t
        while p not in parent:
            parent[p] = prev[p]
            p = prev[p]
    return parent


def _shifts(valves, window_min):
    order = sorted(valves, key=lambda v: -v["runtime_min"])
    for k in range(1, len(order) + 1):
        groups = [order[i:i + k] for i in range(0, len(order), k)]
        total = sum(g[0]["runtime_min"] for g in groups)
        if total <= window_min:
            return groups, total, True
    return [order], order[0]["runtime_min"], False


def design(site, building, zones, trees, eto, source, settings=None):
    """trees: {zone name: count}. Returns a JSON-ready irrigation design."""
    st = DEFAULTS | (settings or {})
    warn, valves = [], []
    for z in zones:
        if z.type == "lawn" and min(z.w, z.h) >= 1.5:
            valves += _lawn_valves(z, st, eto, warn)
        elif z.type in ("lawn", "planting"):
            if z.type == "lawn":
                warn.append(f"{z.name}: lawn narrower than 1.5 m; designed as drip to avoid overspray")
            valves += _drip_valves(z, st, eto, warn)
        if trees.get(z.name):
            valves += _tree_valves(z, trees[z.name], st, eto, warn)
    if not valves:
        return None
    if building and building.x < source[0] < building.x + building.w and building.y < source[1] < building.y + building.h:
        raise ValueError("Water source is inside the building footprint; place it in the open site area")
    clamp = lambda v, a, b: max(a, min(b, v))
    for i, v in enumerate(valves, 1):
        pts = [p[:2] for p in v["heads"]] + [p for l in v["laterals"] for p in l]
        x0, x1, y0, y1 = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
        v["id"], v["at"] = f"V{i:02d}", (clamp(source[0], x0, x1), clamp(source[1], y0, y1))
    shifts, total_min, fits = _shifts(valves, st["watering_window_h"] * 60)
    if not fits:
        warn.append("Watering does not fit the window even with all valves open; extend the window or cut demand")
    parent = _route(source, [v["at"] for v in valves], site, building)

    def path(p):
        while parent[p] is not None:
            yield p
            p = parent[p]
    flows = []
    for g in shifts:
        f = {}
        for v in g:
            for p in path(v["at"]):
                f[p] = f.get(p, 0) + v["flow_m3h"]
        flows.append(f)
    mains = {}
    for p, par in parent.items():
        if par is not None:
            q = max(f.get(p, 0) for f in flows)
            dn = pick_dn(q, st["vmax_ms"])
            mains[p] = dict(start=par, end=p, dn=dn, flow_m3h=round(q, 2), length_m=abs(p[0] - par[0]) + abs(p[1] - par[1]),
                            velocity_ms=round(velocity(q, pe_id(dn)), 2))
    k = 1 + st["minor_loss_pct"] / 100
    crit = (0, None, 0)
    for f, g in zip(flows, shifts):
        for v in g:
            ml = sum(hw_loss(f[p], pe_id(mains[p]["dn"]), mains[p]["length_m"]) * k for p in path(v["at"]))
            head = v["pressure_bar"] * BAR_M + v["loss_m"] + ml + (st["valve_loss_bar"] + st["filter_loss_bar"]) * BAR_M + st["static_lift_m"]
            if head > crit[0]:
                crit = (head, v["id"], ml)
    q_pump = max(sum(v["flow_m3h"] for v in g) for g in shifts)
    h_pump = crit[0] * (1 + st["head_safety_pct"] / 100)
    if h_pump > 100 / 1.5:
        warn.append("Required head is high for PN10 pipe with a 1.5 pressure margin; check the pipe class")
    daily = sum(v["flow_m3h"] * v["runtime_min"] / 60 for v in valves)
    pipes = {}
    for v in valves:
        for dn, ln in v["pipes"].items():
            pipes[dn] = pipes.get(dn, 0) + ln
    for m in mains.values():
        pipes[m["dn"]] = pipes.get(m["dn"], 0) + m["length_m"]
    kinds = lambda name: sum(len(v["heads"]) for v in valves if v["kind"] == name)
    return dict(
        valves=[v | {"flow_m3h": round(v["flow_m3h"], 3), "runtime_min": round(v["runtime_min"], 1), "loss_m": round(v["loss_m"], 2)} for v in valves],
        mains=list(mains.values()), source=source,
        shifts=[[v["id"] for v in g] for g in shifts], daily_runtime_h=round(total_min / 60, 2),
        peak_daily_demand_m3=round(daily, 2), storage_m3=math.ceil(daily * st["storage_days"]),
        pump=dict(flow_m3h=round(q_pump, 2), head_m=round(h_pump, 1), critical_valve=crit[1], main_loss_m=round(crit[2], 2),
                  shaft_kw=round(9.81 * q_pump / 3600 * h_pump / st["pump_eff"], 2)),
        quantities=dict(spray=kinds("spray"), rotor=kinds("rotor"), bubbler=sum(t for t in trees.values()) * st["bubblers_per_tree"],
                        dripline_m=round(sum(v["dripline_m"] for v in valves), 1), valves=len(valves), pipes_m={dn: round(l, 1) for dn, l in sorted(pipes.items())}),
        settings=st, eto_mm_day=eto, warnings=warn)
