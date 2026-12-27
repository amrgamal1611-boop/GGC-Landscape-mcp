"""Reference evapotranspiration: FAO-56 Penman-Monteith (eq. 6) on NASA POWER daily data."""
import datetime as dt
import math
from collections import defaultdict

import httpx

URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = ("T2M_MAX", "T2M_MIN", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN")


def _es(t):
    return 0.6108 * math.exp(17.27 * t / (t + 237.3))


def fao56_eto(tmax, tmin, rh_mean, u2, rs, lat_deg, doy, elev_m, ea=None):
    """Daily ETo in mm. rs in MJ/m2/day, u2 in m/s at 2 m. ea (kPa) overrides RH-derived vapour pressure."""
    t = (tmax + tmin) / 2
    es = (_es(tmax) + _es(tmin)) / 2
    ea = es * rh_mean / 100 if ea is None else ea
    delta = 4098 * _es(t) / (t + 237.3) ** 2
    pressure = 101.3 * ((293 - 0.0065 * elev_m) / 293) ** 5.26
    gamma = 0.000665 * pressure
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * doy / 365)
    decl = 0.409 * math.sin(2 * math.pi * doy / 365 - 1.39)
    ws = math.acos(max(-1, min(1, -math.tan(phi) * math.tan(decl))))
    ra = 24 * 60 / math.pi * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.sin(ws))
    rso = (0.75 + 2e-5 * elev_m) * ra
    rns = 0.77 * rs
    ratio = min(rs / rso, 1.0) if rso > 0 else 0.0
    rnl = 4.903e-9 * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 * (0.34 - 0.14 * math.sqrt(ea)) * (1.35 * ratio - 0.35)
    rn = rns - rnl
    eto = (0.408 * delta * rn + gamma * 900 / (t + 273) * u2 * (es - ea)) / (delta + gamma * (1 + 0.34 * u2))
    return max(eto, 0.0)


def monthly_eto(payload, lat):
    """Mean daily ETo per month from a NASA POWER daily JSON payload."""
    p = payload["properties"]["parameter"]
    elev = payload["geometry"]["coordinates"][2]
    acc = defaultdict(list)
    for day in p["T2M_MAX"]:
        v = [p[k][day] for k in PARAMS]
        if min(v) <= -99:  # POWER fill value for missing data
            continue
        date = dt.datetime.strptime(day, "%Y%m%d")
        acc[date.month].append(fao56_eto(*v, lat, date.timetuple().tm_yday, elev))
    if len(acc) < 12:
        raise ValueError("NASA POWER returned less than 12 months of usable data")
    return {m: round(sum(x) / len(x), 2) for m, x in sorted(acc.items())}


def fetch_eto(lat, lon, years=3):
    end = dt.date.today().year - 1
    q = dict(parameters=",".join(PARAMS), community="AG", latitude=lat, longitude=lon,
             start=f"{end - years + 1}0101", end=f"{end}1231", format="JSON")
    res = httpx.get(URL, params=q, timeout=60)
    res.raise_for_status()
    months = monthly_eto(res.json(), lat)
    peak = max(months, key=months.get)
    return {"peak_eto_mm_day": months[peak], "peak_month": peak, "monthly_mm_day": months,
            "source": f"NASA POWER daily data {q['start'][:4]}-{end}, FAO-56 Penman-Monteith", "lat": lat, "lon": lon}
