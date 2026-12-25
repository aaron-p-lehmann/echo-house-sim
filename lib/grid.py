"""A room as a grid of 5-ft squares, for fights with positions. Plain Python 3, stdlib only.
grid.Grid(house.room("15")): its squares, distance, line of sight and paths. A square is (x, y), its
lower-left corner on the map's grid. Furniture (from the map) blocks sight and movement until it's
removed (knocked over).
"""

import collections
import collections.abc

import lib.settings

# a square: its lower-left corner (x, y) on the map's grid
type Square = tuple[int, int]
# a point on the map, in squares: a door, a corner of a room or of a piece of furniture
type Point = collections.abc.Sequence[float]

STEPS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _nearest_cell(cells: collections.abc.Iterable[Square], at: Point) -> Square:
    """The cell whose centre is the fewest squares across plus up from the point at."""
    return min(cells, key=lambda cell: abs(cell[0] + 0.5 - at[0]) + abs(cell[1] + 0.5 - at[1]))


def _inside(point: Point, poly: collections.abc.Sequence[Point]) -> bool:  # ray casting
    px, py, inside = point[0], point[1], False
    for index, (ax, ay) in enumerate(poly):
        bx, by = poly[index - 1]
        if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax:
            inside = not inside
    return inside


def _crosses(start: Point, end: Point, lo: Point, hi: Point) -> bool:
    """Does the segment start-end touch the box lo-hi? (Liang-Barsky.)"""
    t0, t1 = 0.0, 1.0
    for step, gap in (
        (-(end[0] - start[0]), start[0] - lo[0]),
        (end[0] - start[0], hi[0] - start[0]),
        (-(end[1] - start[1]), start[1] - lo[1]),
        (end[1] - start[1], hi[1] - start[1]),
    ):
        if step == 0:
            if gap < 0: return False  # noqa: E701  # pylint: disable=multiple-statements
        else:
            ratio = gap / step
            if step < 0:
                t0 = max(t0, ratio)
            else:
                t1 = min(t1, ratio)
            if t0 > t1: return False  # noqa: E701  # pylint: disable=multiple-statements
    return True


class Grid:
    """One room as squares: the cells inside its walls, its furniture, and the square inside each
    door."""
    def __init__(self, room: lib.settings.JsonObject) -> None:
        xs = [corner[0] for corner in room["corners"]]
        ys = [corner[1] for corner in room["corners"]]
        self.cells: set[Square] = {
            (cell_x, cell_y)
            for cell_x in range(int(min(xs)), int(max(xs)))
            for cell_y in range(int(min(ys)), int(max(ys)))
            if _inside((cell_x + 0.5, cell_y + 0.5), room["corners"])
        }
        self.furniture: dict[str, lib.settings.JsonObject] = {
            piece["name"]: piece for piece in room.get("furniture", [])
        }
        # the square inside each door
        self.exits: dict[str, Square] = {
            door["to"]: _nearest_cell(self.cells, door["at"]) for door in room.get("exits", [])
        }

    @staticmethod
    def dist(one: Square, other: Square) -> int:
        return max(abs(one[0] - other[0]), abs(one[1] - other[1]))  # squares; diagonals count 5 ft

    def blocked(self, one: Square, other: Square) -> bool:
        """Furniture between the middles of two squares."""
        ca, cb = (one[0] + 0.5, one[1] + 0.5), (other[0] + 0.5, other[1] + 0.5)
        return any(_crosses(ca, cb, piece["lo"], piece["hi"]) for piece in self.furniture.values())

    def sees(self, one: Square, other: Square) -> bool:
        return not self.blocked(one, other)

    def next_to(self, square: Square, name: str) -> bool:  # is square beside a piece of furniture?
        piece = self.furniture.get(name)
        if not piece:
            return False
        return any(
            _crosses(
                (square[0] + 0.5, square[1] + 0.5),
                (square[0] + 0.5 + dx, square[1] + 0.5 + dy),
                piece["lo"],
                piece["hi"],
            )
            for dx, dy in STEPS
        )

    def paths(
        self, start: Square, walls: collections.abc.Container[Square]
    ) -> dict[Square, Square | None]:
        """Fewest steps from start to every square it can reach; walls = squares it can't pass
        (enemies)."""
        prev: dict[Square, Square | None] = {start: None}
        queue = collections.deque([start])
        while queue:
            square = queue.popleft()
            for dx, dy in STEPS:
                neighbor = (square[0] + dx, square[1] + dy)
                if (
                    neighbor in self.cells
                    and neighbor not in prev
                    and neighbor not in walls
                    and not self.blocked(square, neighbor)
                ):
                    prev[neighbor] = square
                    queue.append(neighbor)
        return prev

    @staticmethod
    def route(prev: dict[Square, Square | None], end: Square | None) -> list[Square]:
        out: list[Square] = []
        while end is not None:
            out.append(end)
            end = prev[end]
        return out[::-1]


# Accepted until Joseph's refactor (PR #14): a formation's shape, one value per argument
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def formation(
    grid: Grid, front: Square, width: int, row: Square, back: Square, count: int
) -> list[Square]:
    """Squares for count characters in marching order, any party size (Joseph, Dec 23). The first
    stands on front; each row holds width characters, the next one row step further along it; each
    row starts one back step behind the last. A square that's off the floor, or taken, moves to the
    nearest open one. -> [(x, y), ...], the front first.
    """
    out: list[Square] = []
    for index in range(count):
        row_index, col_index = divmod(index, width)
        want = (
            front[0] + row_index * back[0] + col_index * row[0],
            front[1] + row_index * back[1] + col_index * row[1],
        )
        out.append(nearest_open(grid, want, out))
    return out


def party_squares(
    grid: Grid, party_formation: lib.settings.JsonObject, count: int
) -> list[Square]:
    """formation() for a fight's party_formation setting: squares for count characters in marching
    order."""
    return formation(
        grid,
        party_formation["front"],
        party_formation["width"],
        party_formation["row"],
        party_formation["back"],
        count,
    )


def nearest_open(
    grid: Grid, want: Square, taken: collections.abc.Container[Square] = ()
) -> Square:
    """want if it's on the floor and not taken, else the nearest square that is (ties: the lowest y,
    then x)."""
    free = [square for square in grid.cells if square not in taken]
    if not free:
        raise ValueError("no open square left in the room")
    if want in free:
        return want
    return min(free, key=lambda cell: (Grid.dist(cell, want), cell[1], cell[0]))


def start_square(
    pos: lib.settings.JsonObject, party_formation: lib.settings.JsonObject, party_size: int
) -> Square:
    """Where a monster wants to start (a fight's position): a square in the room, or offset from
    the start of the row of the first or last character in the party's formation."""
    offset_x, offset_y, _ = pos["offset"]  # z: the room's own level for now (issue #10)
    if pos["from"] == "room":
        return (offset_x, offset_y)
    row = 0 if pos["from"] == "first" else (party_size - 1) // party_formation["width"]
    return (
        party_formation["front"][0] + row * party_formation["back"][0] + offset_x,
        party_formation["front"][1] + row * party_formation["back"][1] + offset_y,
    )
