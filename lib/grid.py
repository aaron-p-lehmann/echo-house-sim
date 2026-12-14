"""A room as a grid of 5-ft squares, for fights with positions. Plain Python 3, stdlib only.
grid.Grid(house.room("15")): its squares, distance, line of sight and paths. A square is (x, y), its lower-left corner
on the map's grid. Furniture (from the map) blocks sight and movement until it's removed (knocked over)."""
from collections import deque

STEPS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _inside(p, poly):   # ray casting
    x, y, c = p[0], p[1], False
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: c = not c
    return c


def _crosses(a, b, lo, hi):
    """Does the segment a-b touch the box lo-hi? (Liang-Barsky.)"""
    t0, t1 = 0.0, 1.0
    for p, q in ((-(b[0] - a[0]), a[0] - lo[0]), (b[0] - a[0], hi[0] - a[0]), (-(b[1] - a[1]), a[1] - lo[1]), (b[1] - a[1], hi[1] - a[1])):
        if p == 0:
            if q < 0: return False
        else:
            r = q / p
            if p < 0: t0 = max(t0, r)
            else: t1 = min(t1, r)
            if t0 > t1: return False
    return True


class Grid:
    def __init__(s, room):
        xs, ys = [c[0] for c in room["corners"]], [c[1] for c in room["corners"]]
        s.cells = {(x, y) for x in range(int(min(xs)), int(max(xs))) for y in range(int(min(ys)), int(max(ys)))
                   if _inside((x + .5, y + .5), room["corners"])}
        s.furniture = {f["name"]: f for f in room.get("furniture", [])}
        s.exits = {e["to"]: min(s.cells, key=lambda c: abs(c[0] + .5 - e["at"][0]) + abs(c[1] + .5 - e["at"][1])) for e in room.get("exits", [])}   # the square inside each door

    @staticmethod
    def dist(a, b): return max(abs(a[0] - b[0]), abs(a[1] - b[1]))   # squares; diagonals count 5 ft

    def blocked(s, a, b):
        """Furniture between the middles of two squares."""
        ca, cb = (a[0] + .5, a[1] + .5), (b[0] + .5, b[1] + .5)
        return any(_crosses(ca, cb, f["lo"], f["hi"]) for f in s.furniture.values())

    def sees(s, a, b): return not s.blocked(a, b)

    def next_to(s, c, name):   # is square c beside a piece of furniture?
        f = s.furniture.get(name)
        return bool(f) and any(_crosses((c[0] + .5, c[1] + .5), (c[0] + .5 + dx, c[1] + .5 + dy), f["lo"], f["hi"]) for dx, dy in STEPS)

    def paths(s, start, walls):
        """Fewest steps from start to every square it can reach; walls = squares it can't pass (enemies)."""
        prev, q = {start: None}, deque([start])
        while q:
            c = q.popleft()
            for dx, dy in STEPS:
                n = (c[0] + dx, c[1] + dy)
                if n in s.cells and n not in prev and n not in walls and not s.blocked(c, n):
                    prev[n] = c; q.append(n)
        return prev

    @staticmethod
    def route(prev, end):
        out = []
        while end is not None: out.append(end); end = prev[end]
        return out[::-1]
