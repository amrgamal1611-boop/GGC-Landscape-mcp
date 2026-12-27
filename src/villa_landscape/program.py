"""Room kinds and the automatic room programme."""

# people, equipment W, sockets, conditioned, wet, relative area weight
KINDS = {
    "majlis": (10, 200, 6, True, False), "living": (6, 300, 8, True, False), "dining": (8, 150, 4, True, False),
    "bedroom": (2, 150, 6, True, False), "master": (2, 250, 8, True, False), "kitchen": (2, 1500, 8, True, True),
    "bathroom": (0, 0, 1, False, True), "wc": (0, 0, 1, False, True), "laundry": (0, 500, 3, False, True),
    "staff": (1, 100, 3, True, False), "office": (2, 300, 6, True, False), "gym": (3, 500, 6, True, False),
    "cinema": (8, 500, 6, True, False), "store": (0, 0, 1, False, False), "garage": (0, 0, 2, False, False),
    "circulation": (0, 0, 2, True, False)}


def auto_rooms(footprint, floors, bedrooms):
    """Weighted programme that fills 82% of each floor; the rest is walls and circulation."""
    ground = [("Majlis", "majlis", 17), ("Dining", "dining", 9), ("Living", "living", 18), ("Kitchen", "kitchen", 11),
              ("Guest WC", "wc", 3), ("Staff room", "staff", 5), ("Staff bath", "bathroom", 2.2), ("Laundry", "laundry", 4)]
    if footprint > 300:
        ground += [("Family majlis", "majlis", 12), ("Office", "office", 6)]
    if footprint > 550:
        ground += [("Cinema", "cinema", 9), ("Gym", "gym", 9), ("Store", "store", 4)]
    beds = [("Master bedroom", "master", 16, "Master bath", 5)] + [(f"Bedroom {i}", "bedroom", 11, f"Bath {i}", 3) for i in range(2, bedrooms + 1)]
    plan = {0: ground}
    if floors == 1:
        for n, k, w, bn, bw in beds:
            plan[0] += [(n, k, w), (bn, "bathroom", bw)]
    else:
        for f in range(1, floors):
            plan[f] = [(f"Family hall {f}", "living", 12)]
        for i, (n, k, w, bn, bw) in enumerate(beds):
            plan[1 + i % (floors - 1)] += [(n, k, w), (bn, "bathroom", bw)]
    out = []
    for f, rows in plan.items():
        tot = sum(r[2] for r in rows)
        out += [dict(name=n, kind=k, floor=f, area=round(footprint * .82 * w / tot, 1)) for n, k, w in rows]
    return out
