"""Concept cooling loads, electrical loads with cable sizing, and plumbing allowances."""
import math

from .finishes import exposed
from .program import KINDS

DEFAULTS = dict(
    floor_height_m=3.2, window_wall_ratio=0.15, indoor_c=24.0, outdoor_c=46.0, humidity_diff_gkg=5.0,
    u_wall=0.342, u_roof=0.202, u_window=2.668, shgc=0.25, solar_w_m2=550.0, solar_air_wall_k=8.0, solar_air_roof_k=25.0,
    fresh_air_lps_person=3.5, fresh_air_lps_m2=0.3, cooling_safety_pct=10.0, hot_climate_capacity=0.85, eer=11.0,
    light_w_m2=8.0, light_point_w=12.0, voltage=230.0, power_factor=0.9, ambient_factor=0.87, grouping_factor=0.80,
    vd_final_pct=3.0, vd_feeder_pct=1.5, df_light=0.8, df_socket=0.4, df_ac=0.9, df_heater=0.5, df_fixed=0.7,
    ev_charger_kw=0.0, litres_per_person_day=250.0, water_storage_days=2.0)

SPLITS = (12000, 18000, 24000)
MCB = (10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400)
# mm2: (A, 2 loaded cores; A, 3 loaded cores; ohm/km at 20 C). Copper, PVC, method B1, 30 C
# (IEC 60364-5-52 tables B.52.2/B.52.4 and IEC 60228 class 2). Verify against the adopted code edition.
CU = {1.5: (17.5, 15.5, 12.1), 2.5: (24, 21, 7.41), 4: (32, 28, 4.61), 6: (41, 36, 3.08), 10: (57, 50, 1.83), 16: (76, 68, 1.15),
      25: (101, 89, .727), 35: (125, 110, .524), 50: (151, 134, .387), 70: (192, 171, .268), 95: (232, 207, .193), 120: (269, 239, .153)}


def cooling(rooms, b, st):
    dt, k = st["outdoor_c"] - st["indoor_c"], 1 + st["cooling_safety_pct"] / 100
    h, top, out = st["floor_height_m"], b["floors"] - 1, []
    for r in rooms:
        people, equip, _, cond, _ = KINDS[r["kind"]]
        if not cond:
            continue
        ext = exposed(r, b) * h
        win = ext * st["window_wall_ratio"]
        air = people * st["fresh_air_lps_person"] + r["area_m2"] * st["fresh_air_lps_m2"]
        parts = dict(
            walls=(ext - win) * st["u_wall"] * (dt + st["solar_air_wall_k"]),
            roof=r["area_m2"] * st["u_roof"] * (dt + st["solar_air_roof_k"]) if r["floor"] == top else 0,
            windows=win * (st["u_window"] * dt + st["shgc"] * st["solar_w_m2"]),
            people=people * 130, lighting=r["area_m2"] * st["light_w_m2"], equipment=equip,
            fresh_air=air * (1.2 * dt + 3.0 * st["humidity_diff_gkg"]))
        w = sum(parts.values()) * k
        out.append(dict(room=r["name"], floor=r["floor"], kind=r["kind"], area_m2=r["area_m2"], load_w=round(w), load_tr=round(w / 3517, 2),
                        nominal_btu=round(w * 3.412 / st["hot_climate_capacity"]), parts_w={a: round(v) for a, v in parts.items()}))
    return out


def ac_units(loads, system):
    """Choose nominal units. Wall splits: equal units, at most 24,000 BTU/h each. Ducted: rounded up to half a ton."""
    for l in loads:
        need = l["nominal_btu"]
        if system == "split":
            n = math.ceil(need / SPLITS[-1])
            size = next(s for s in SPLITS if s >= need / n)
            l["units"], l["unit_btu"] = n, size
        else:
            half = math.ceil(need / 6000)
            n = math.ceil(half / 10)  # up to 5 TR per unit
            l["units"], l["unit_btu"] = n, math.ceil(half / n) * 6000
    return loads


def _iz(mm2, three, st):
    return CU[mm2][1 if three else 0] * st["ambient_factor"] * st["grouping_factor"]


def pick_cable(current, breaker, length, three, limit_pct, st, allow_parallel=False):
    """Smallest copper size with Iz >= In and voltage drop within the limit. Returns (mm2, runs, vd%)."""
    for runs in (1, 2, 3, 4) if allow_parallel else (1,):
        for mm2, (_, _, r20) in CU.items():
            if runs * _iz(mm2, three, st) < breaker:
                continue
            r, x = r20 * 1.2 / 1000 / runs, 0.08 / 1000 / runs  # hot conductor
            pf = st["power_factor"]
            z = r * pf + x * math.sqrt(1 - pf * pf)
            vd = (math.sqrt(3) if three else 2) * current * z * length / (st["voltage"] * (math.sqrt(3) if three else 1)) * 100
            if vd <= limit_pct:
                return mm2, runs, round(vd, 2)
    raise ValueError(f"No cable up to 120 mm2 suits {current:.0f} A over {length:.0f} m; split the load or shorten the run")


def _breaker(amps, minimum=10):
    for m in MCB:
        if m >= amps and m >= minimum:
            return m
    raise ValueError(f"{amps:.0f} A is above the 400 A range of this concept tool; a transformer or split supply is needed")


def electrical(rooms, b, loads, st, pump_kw=0.0, garden_lights=0):
    v, pf, h = st["voltage"], st["power_factor"], st["floor_height_m"]
    cx, cy = b["x"] + b["w"] / 2, b["y"] + b["h"] / 2
    circuits, points = [], dict(lights=0, sockets=0)

    def add(floor, name, kind, watts, dist, minimum, npts=1, three=False):
        amps = watts / (v * pf * (3 if three else 1))
        br = _breaker(amps * (1.25 if kind in ("ac", "heater", "fixed") else 1), minimum)
        mm2, _, vd = pick_cable(amps, br, dist, three, st["vd_final_pct"], st)
        circuits.append(dict(board=f"DB-{floor}" if floor >= 0 else "MDB", circuit=name, kind=kind, watts=round(watts), phases=3 if three else 1,
                             amps=round(amps, 1), breaker_a=br, wire_mm2=mm2, vd_pct=vd, length_m=round(dist + 2 * (npts - 1), 1)))
    for f in range(b["floors"]):
        fl = [r for r in rooms if r["floor"] == f]
        dist = {r["name"]: abs(r["x"] + r["w"] / 2 - cx) + abs(r["y"] + r["h"] / 2 - cy) + 4 for r in fl}
        for kind, limit, per, minimum in (("light", 1200, st["light_point_w"], 10), ("socket", 8, 1, 20)):
            batch, tot, far, n = [], 0, 0, 1
            queue = []
            for r in sorted(fl, key=lambda r: dist[r["name"]]):
                pts = max(1, math.ceil(r["area_m2"] * st["light_w_m2"] / per)) if kind == "light" else KINDS[r["kind"]][2]
                points["lights" if kind == "light" else "sockets"] += pts
                queue += [r["name"]] * pts
            cap = int(limit // per) if kind == "light" else limit
            for i in range(0, len(queue), cap):
                part = queue[i:i + cap]
                far = max(dist[x] for x in part)
                add(f, f"{'Lighting' if kind == 'light' else 'Sockets'} {i // cap + 1}", kind, len(part) * (per if kind == "light" else 300), far, minimum, len(part))
        for l in (l for l in loads if l["floor"] == f):
            w = l["unit_btu"] / st["eer"]
            for u in range(l["units"]):
                add(f, f"AC {l['room']} {u + 1}", "ac", w, dist[l["room"]], 20, three=l["unit_btu"] >= 48000)
        for r in fl:
            if r["kind"] in ("bathroom", "kitchen"):
                add(f, f"Water heater {r['name']}", "heater", 1500, dist[r["name"]], 16)
            if r["kind"] == "kitchen":
                add(f, f"Cooker {r['name']}", "fixed", 6000, dist[r["name"]], 32)
            if r["kind"] == "laundry":
                add(f, f"Laundry {r['name']}", "fixed", 2500, dist[r["name"]], 20)
    ext = cx + b["y"]
    if pump_kw:
        add(-1, "Irrigation pump", "fixed", pump_kw / .8 * 1000, ext, 16)
    if garden_lights:
        n = math.ceil(garden_lights / 40)
        for i in range(n):
            add(-1, f"Garden lighting {i + 1}", "light", garden_lights / n * 15, ext, 10, math.ceil(garden_lights / n))
    if st["ev_charger_kw"]:
        add(-1, "EV charger", "fixed", st["ev_charger_kw"] * 1000, ext, 32, three=st["ev_charger_kw"] > 7.4)
    df = {k: st[f"df_{k}"] for k in ("light", "socket", "ac", "heater", "fixed")}

    def balance(cs):
        ph = [0.0, 0.0, 0.0]
        for c in sorted(cs, key=lambda c: -c["watts"] * df[c["kind"]]):
            w = c["watts"] * df[c["kind"]]
            if c["phases"] == 3:
                ph = [p + w / 3 for p in ph]
                c["phase"] = "3ph"
            else:
                i = ph.index(min(ph))
                ph[i] += w
                c["phase"] = f"L{i + 1}"
        return ph
    feeders, total = [], [0.0, 0.0, 0.0]
    for board in [f"DB-{f}" for f in range(b["floors"])] + ["MDB"]:
        ph = sorted(balance([c for c in circuits if c["board"] == board]), reverse=True)
        order = sorted(range(3), key=lambda i: total[i])  # lightest main phase takes the heaviest
        for i, p in zip(order, ph):
            total[i] += p
        if board == "MDB":
            continue
        amps = ph[0] / (v * pf)
        length = b["h"] / 2 + int(board[3:]) * h + 5
        br = _breaker(amps * 1.1, 32)
        mm2, runs, vd = pick_cable(amps, br, length, True, st["vd_feeder_pct"], st, True)
        feeders.append(dict(feeder=f"MDB to {board}", amps=round(amps, 1), breaker_a=br, cable=f"{runs} x 4C x {mm2} mm2", mm2=mm2, runs=runs, length_m=round(length, 1), vd_pct=vd))
    amps = max(total) / (v * pf)
    length = b["y"] + b["x"] + 5
    br = _breaker(amps * 1.1, 63)
    mm2, runs, vd = pick_cable(amps, br, length, True, st["vd_feeder_pct"], st, True)
    feeders.append(dict(feeder="Meter to MDB", amps=round(amps, 1), breaker_a=br, cable=f"{runs} x 4C x {mm2} mm2", mm2=mm2, runs=runs, length_m=round(length, 1), vd_pct=vd))
    q = {}

    def put(code, n):
        q[code] = q.get(code, 0) + n
    tag = lambda a: str(a).replace(".", "_")
    for c in circuits:
        put(f"WIRE_CU_{tag(c['wire_mm2'])}", c["length_m"] * (5 if c["phases"] == 3 else 3) * 1.1)
    for f in feeders:
        put(f"CABLE_CU_4C_{tag(max(f['mm2'], 6))}", f["length_m"] * f["runs"] * 1.05)
    put("LIGHT_INDOOR", points["lights"]); put("SOCKET", points["sockets"]); put("DB_FINAL", b["floors"]); put("DB_MAIN", 1)
    put("BREAKER", len(circuits) + b["floors"]); put("EARTHING", 1)
    return dict(connected_kw=round(sum(c["watts"] for c in circuits) / 1000, 1), demand_kw=round(sum(total) / 1000, 1),
                demand_kva=round(sum(total) / 1000 / pf, 1), phase_kw=[round(p / 1000, 1) for p in total],
                main_breaker_a=br, feeders=feeders, circuits=circuits), q


def plumbing(rooms, bedrooms, st):
    n = lambda *k: sum(r["kind"] in k for r in rooms)
    bath, wc, kit, lau = n("bathroom"), n("wc"), n("kitchen"), n("laundry")
    people = 2 * bedrooms + n("staff")
    store = people * st["litres_per_person_day"] * st["water_storage_days"] / 1000
    q = {"SANITARY_BATH": bath, "SANITARY_WC": wc, "SINK": kit + lau, "WATER_HEATER": bath + kit, "FAN_EXHAUST": bath + wc + kit,
         "PIPE_PPR": 28 * bath + 12 * wc + 16 * kit + 12 * lau, "PIPE_DRAIN": 14 * bath + 8 * wc + 8 * kit + 6 * lau,
         "TANK_WATER_M3": math.ceil(store), "PUMP_BOOSTER": 1}
    return dict(people=people, daily_m3=round(people * st["litres_per_person_day"] / 1000, 2), storage_m3=math.ceil(store)), {k: v for k, v in q.items() if v}


def design(rooms, b, system, st, pump_kw, garden_lights):
    loads = ac_units(cooling(rooms, b, st), system)
    elec, q = electrical(rooms, b, loads, st, pump_kw, garden_lights)
    beds = sum(r["kind"] in ("bedroom", "master") for r in rooms)
    water, q2 = plumbing(rooms, beds, st)
    for l in loads:
        code = f"AC_SPLIT_{l['unit_btu'] // 1000}" if system == "split" else "AC_DUCTED_TR"
        q2[code] = q2.get(code, 0) + (l["units"] if system == "split" else l["units"] * l["unit_btu"] / 12000)
    area = sum(l["area_m2"] for l in loads)
    tr = sum(l["load_tr"] for l in loads)
    warn = []
    if tr and not 10 <= area / tr <= 40:
        warn.append(f"Cooling works out at {area / tr:.0f} m2 per ton, outside the usual 10-40; check the inputs")
    hvac = dict(system=system, sum_of_room_peaks_tr=round(tr, 1), installed_nominal_tr=round(sum(l["units"] * l["unit_btu"] for l in loads) / 12000, 1),
                m2_per_tr=round(area / tr, 1) if tr else None, rooms=loads)
    return dict(hvac=hvac, electrical=elec, water=water, settings=st), {k: round(n, 2) for k, n in (q | q2).items()}, warn
