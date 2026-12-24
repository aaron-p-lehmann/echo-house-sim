"""A room as a grid of 5-ft squares, for fights with positions. Plain Python 3, stdlib only.
grid.Grid(house.room("15")): its squares, distance, line of sight and paths. A square is (x, y), its
lower-left corner on the map's grid. Furniture (from the map) blocks sight and movement until it's
removed (knocked over).
"""

from collections import deque

STEPS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _nearest_cell(cells, at):
    """The cell whose centre is the fewest squares across plus up from the point at."""
    return min(cells, key=lambda c: abs(c[0] + 0.5 - at[0]) + abs(c[1] + 0.5 - at[1]))


def _inside(p, poly):  # ray casting
    x, y, c = p[0], p[1], False
    for i, (ax, ay) in enumerate(poly):
        bx, by = poly[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


def _crosses(a, b, lo, hi):
    """Does the segment a-b touch the box lo-hi? (Liang-Barsky.)"""
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-(b[0] - a[0]), a[0] - lo[0]),
        (b[0] - a[0], hi[0] - a[0]),
        (-(b[1] - a[1]), a[1] - lo[1]),
        (b[1] - a[1], hi[1] - a[1]),
    ):
        if p == 0:
            if q < 0: return False  # noqa: E701  # pylint: disable=multiple-statements
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1: return False  # noqa: E701  # pylint: disable=multiple-statements
    return True


class Grid:
    """One room as squares: the cells inside its walls, its furniture, and the square inside each
    door."""
    def __init__(self, room):
        xs, ys = [c[0] for c in room["corners"]], [c[1] for c in room["corners"]]
        self.cells = {
            (x, y)
            for x in range(int(min(xs)), int(max(xs)))
            for y in range(int(min(ys)), int(max(ys)))
            if _inside((x + 0.5, y + 0.5), room["corners"])
        }
        self.furniture = {f["name"]: f for f in room.get("furniture", [])}
        # the square inside each door
        self.exits = {e["to"]: _nearest_cell(self.cells, e["at"]) for e in room.get("exits", [])}

    @staticmethod
    def dist(a, b):
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]))  # squares; diagonals count 5 ft

    def blocked(self, a, b):
        """Furniture between the middles of two squares."""
        ca, cb = (a[0] + 0.5, a[1] + 0.5), (b[0] + 0.5, b[1] + 0.5)
        return any(_crosses(ca, cb, f["lo"], f["hi"]) for f in self.furniture.values())

    def sees(self, a, b):
        return not self.blocked(a, b)

    def next_to(self, c, name):  # is square c beside a piece of furniture?
        f = self.furniture.get(name)
        return bool(f) and any(
            _crosses((c[0] + 0.5, c[1] + 0.5), (c[0] + 0.5 + dx, c[1] + 0.5 + dy), f["lo"], f["hi"])
            for dx, dy in STEPS
        )

    def paths(self, start, walls):
        """Fewest steps from start to every square it can reach; walls = squares it can't pass
        (enemies)."""
        prev, q = {start: None}, deque([start])
        while q:
            c = q.popleft()
            for dx, dy in STEPS:
                n = (c[0] + dx, c[1] + dy)
                if n in self.cells and n not in prev and n not in walls and not self.blocked(c, n):
                    prev[n] = c
                    q.append(n)
        return prev

    @staticmethod
    def route(prev, end):
        out = []
        while end is not None:
            out.append(end)
            end = prev[end]
        return out[::-1]


def formation(grid, front, width, row, back, n):
    """Squares for n characters in marching order, any party size (Joseph, Dec 23). The first stands
    on front; each row holds width characters, the next one row step further along it; each row
    starts one back step behind the last. A square that's off the floor, or taken, moves to the
    nearest open one. -> [(x, y), ...], the front first.
    """
    out = []
    for i in range(n):
        r, c = divmod(i, width)
        want = (front[0] + r * back[0] + c * row[0], front[1] + r * back[1] + c * row[1])
        out.append(nearest_open(grid, want, out))
    return out


def nearest_open(grid, want, taken=()):
    """want if it's on the floor and not taken, else the nearest square that is (ties: the lowest y,
    then x)."""
    free = [c for c in grid.cells if c not in taken]
    if not free:
        raise ValueError("no open square left in the room")
    return want if want in free else min(free, key=lambda c: (Grid.dist(c, want), c[1], c[0]))
