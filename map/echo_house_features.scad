// =====================================================================
// Echo House -- feature library: chimneys, hearths, stairs, garderobes.
//
// Companion to map_modeller.scad (include that first).  Nothing here
// changes the library; these modules just sit on top of what build()
// draws, using the same grid-to-millimetre conversion (real_point).
//
// A "cell" is the grid square whose lower-left corner is the point given.
// =====================================================================

// ---------- cell helpers ----------------------------------------------
cell_lo  = function (c) let(p = real_point(c)) [p[0], p[1]];
cell_hi  = function (c) let(p = real_point([c[0] + 1, c[1] + 1])) [p[0], p[1]];
cell_mid = function (c) (cell_lo(c) + cell_hi(c)) / 2;

// ---------- tunables ---------------------------------------------------
// roof_pier_plinth: set it true in a file with no roof slab under the piers, and each roof pier gets a
// small square plinth the height of a floor slab to stand on.
stack_inset      = 0.8;    // mm kept clear of the cell edge so neighbouring walls still read
hearth_rise      = 1.2;    // mm the firebox floor sits above the slab (the hearth stone)
hearth_w         = 0.54;   // opening width as a fraction of a square
hearth_h         = 11;     // mm to the top of the arch
stair_rise       = wall_height * 0.62;   // total height a flight climbs
stair_treads     = 4;      // treads per square of run

// ---------- chimney stack ---------------------------------------------
// A chimney breast built against a wall.  `c` is the grid square it stands
// in; `angle` is the way the hearth faces (0 = south, -90 = west, 180 = north,
// 90 = east) and the wall it backs onto is on the opposite side of the square.
//
//   depth   - how far it projects from the wall, in squares.  0.5 is the
//             normal case (2.5 ft); 1 is a full square (the great hall).
//   hearth  - cut a firebox with a round arch, a hearth stone and a mantel
//             shelf into the face.  false = a plain breast over the flue.
//   angle   - 0, 90, 180, -90 against a wall; 45, 135, -45, -135 sets the hearth
//             diagonally in a corner (see corner_hearth; depth is then the leg
//             length along each wall).
//   roof    - the stack seen above a roof: a free-standing square pier with
//             a corbelled crown and a chimney pot (depth is ignored).
//
// Two fireplaces on opposite sides of a wall share a flue: list one for each
// side, each in the square on its own side of the wall.
//
// The look, bottom to top: plinth course, breast, three corbel courses
// stepping in on the front and sides, a slimmer shaft, and (on roofs) three
// corbel courses stepping back out into a crown.  The flue is a square hole
// down the middle you can see into from above.
module chimney_stack(c, angle = 0, hearth = true, roof = false, depth = 0.5)
{
    if (!roof && angle % 90 != 0)
        corner_hearth(c, angle, hearth, depth);
    else
        flat_hearth(c, angle, hearth, roof, depth);
}

// ---------- corner hearth ----------------------------------------------
// A hearth set diagonally in a room corner.  `c` is the grid square that holds
// the corner, `angle` is the way the hearth faces: 45 = south-east (corner is
// the square's north-west), 135 = north-east, -135 = north-west, -45 = south-west.
// `leg` is how far the breast runs along each wall, in squares.  It is a
// triangular breast with the same courses and corbels as the flat one.
module corner_hearth(c, angle, hearth = true, leg = 0.75)
{
    s    = real_unit;
    z0   = slab_thick;
    top  = wall_height - z0;
    face_dx = -sin(angle) > 0 ? 1 : -1;      // which way the hearth faces, x and y
    face_dy =  cos(angle) > 0 ? 1 : -1;
    apex = cell_mid(c) - [face_dx, face_dy] * s / 2;   // the room corner the breast sits in
    h    = leg * s / sqrt(2);                // distance from the corner to the diagonal face
    w    = s * hearth_w;
    flue = s * 0.20;
    lower = [[0.0, 0.0, 1.2], [stack_inset, 1.2, 15.0], [1.9, 15.0, 16.4],
             [3.0, 16.4, 17.8], [4.1, 17.8, 19.2]];
    translate(concat(apex, [0])) rotate(angle) {
        difference() {
            union() {
                for (r = lower) corner_course(h, r[0], z0 + r[1], r[2] - r[1]);
                corner_course(h, 5.1, z0 + 19.2, top - 19.2);
                if (hearth) {
                    translate([-(w / 2 + 2.5), h - stack_inset - 0.5, 0]) cube([w + 5, 7.5, z0 + hearth_rise]);
                    translate([-(w / 2 + 3.5), h - stack_inset - 1.2, z0 + hearth_rise + hearth_h + 1.2])
                        cube([w + 7, 3.2, 1.5]);
                }
            }
            translate([0, h * 0.55, z0 + 7]) linear_extrude(top + 20) square(flue, center = true);
            if (hearth)
                translate([0, h - stack_inset + 0.01, z0 + hearth_rise])
                    hearth_opening(w, hearth_h, h * 0.55);
        }
    }
}

// One course of a corner breast: a right-angled triangle with its point in the
// corner, shrunk toward the corner so it stays tight against both walls.
module corner_course(h, inset, z, height)
{
    k = h - inset;
    translate([0, 0, z]) linear_extrude(height)
        polygon([[0, 0], [-k, k], [k, k]]);
}

module flat_hearth(c, angle = 0, hearth = true, roof = false, depth = 0.5)
{
    s     = real_unit;
    z0    = slab_thick;
    top   = roof ? 27 : wall_height - z0;     // height of the shaft above z0
    flue  = s * 0.20;
    full  = roof || depth >= 1;
    front = -s / 2 + (roof ? 1 : depth) * s;  // front edge of the square, local y
    face  = front - stack_inset;              // the face the hearth is cut into
    w     = s * hearth_w;
    flue_y = full ? 0 : -s / 2 + 0.15 * s;    // flue sits toward the wall on a half-depth breast
    // [inset from the edge, z from, z to]  -- all relative to z0
    lower = [[0.0, 0.0, 1.2],                 // plinth course
             [stack_inset, 1.2, 15.0],        // breast
             [1.9, 15.0, 16.4],               // corbel 1
             [3.0, 16.4, 17.8],               // corbel 2
             [4.1, 17.8, 19.2]];              // corbel 3
    shaft_inset = 5.1;
    crown = [[4.1, top, top + 1.4],
             [3.0, top + 1.4, top + 2.8],
             [1.9, top + 2.8, top + 4.2]];
    translate(concat(cell_mid(c), [0])) rotate(angle) {
        difference() {
            union() {
                for (r = lower) stack_course(r, z0, s, front, roof);
                stack_course([shaft_inset, 19.2, top], z0, s, front, roof);
                if (roof && !is_undef(roof_pier_plinth) && roof_pier_plinth)
                    translate([-s / 2, -s / 2, 0]) cube([s, s, z0]);
                if (roof) {
                    for (r = crown) stack_course(r, z0, s, front, roof);
                    // chimney pot
                    translate([0, 0, z0 + top + 4.2]) cylinder(d = 8, h = 4.5);
                    translate([0, 0, z0 + top + 8.7]) cylinder(d1 = 8, d2 = 9.5, h = 1.2);
                }
                if (hearth) {
                    // hearth stone, laid on the floor in front of the opening
                    translate([-(w / 2 + 2.5), face - 0.5, 0]) cube([w + 5, 7.5, z0 + hearth_rise]);
                    // mantel shelf
                    translate([-(w / 2 + 3.5), face - 1.2, z0 + hearth_rise + hearth_h + 1.2])
                        cube([w + 7, 3.2, 1.5]);
                }
            }
            // flue, from just above the firebox to the open top
            translate([0, flue_y, z0 + 7]) linear_extrude(top + 20) square(flue, center = true);
            if (hearth)
                // firebox: a box topped by a half-round arch, cut in from the front face
                translate([0, face + 0.01, z0 + hearth_rise])
                    hearth_opening(w, hearth_h, s * (full ? 0.62 : 0.30));
        }
    }
}

// One course of a chimney breast.  `r` is [inset, z from, z to].  Against a
// wall the back of the course stays flush with the square's edge; a roof
// pier is inset all round.
module stack_course(r, z0, s, front, roof)
{
    ylo = roof ? -(s / 2 - r[0]) : -s / 2;
    yhi = roof ? (s / 2 - r[0]) : front - r[0];
    translate([-(s - 2 * r[0]) / 2, ylo, z0 + r[1]])
        cube([s - 2 * r[0], yhi - ylo, r[2] - r[1]]);
}

// Arched opening whose face is at y = 0 and which runs back along -y.
module hearth_opening(w, h, depth)
{
    translate([-w / 2, -depth, 0]) cube([w, depth + 3, h - w / 2]);
    translate([0, 3, h - w / 2]) rotate([90, 0, 0]) cylinder(d = w, h = depth + 3);
}

// ---------- arched chimney base ------------------------------------------
// A solid block spanning a tunnel, carrying a chimney above it, with a round-topped
// passage through it so the tunnel stays open.  `a` and `b` are opposite corners of the
// block in grid squares; the passage runs the long way (south-north when the block is
// taller than wide) and is `arch_w` squares wide.
module tunnel_arch_base(a, b, arch_w = 0.8)
{
    lo = real_point(a);  hi = real_point(b);
    s  = real_unit;      z0 = slab_thick;
    w  = arch_w * s;     rise = 14;
    cx = (lo[0] + hi[0]) / 2;
    len = hi[1] - lo[1];
    difference() {
        translate([lo[0], lo[1], z0]) cube([hi[0] - lo[0], len, wall_height - z0]);
        translate([cx - w / 2, lo[1] - 1, z0 - 0.01]) cube([w, len + 2, rise]);
        translate([cx, lo[1] - 1, z0 + rise]) rotate([-90, 0, 0]) cylinder(d = w, h = len + 2);
    }
}

// ---------- garderobe (privy) ------------------------------------------
// A half-square masonry box with a seat hole and a slit window, set on a
// corbel course.  `p` is the lower-left of the half-square, grid units.
module garderobe(p)
{
    lo = real_point(p);
    a = real_unit / 2;
    translate([lo[0], lo[1], 0]) {
        difference() {
            union() {
                translate([0, 0, slab_thick]) cube([a, a, wall_height - slab_thick - 2]);
                translate([-0.8, -0.8, slab_thick + 7]) cube([a + 1.6, a + 1.6, 1.4]);   // corbel
            }
            translate([a / 2, a / 2, slab_thick + 6]) cylinder(d = 5.2, h = 40, $fn = 24);   // seat
            translate([a / 2 - 0.7, -1, slab_thick + 14]) cube([1.4, 3, 7]);              // slit window
        }
    }
}

// ---------- stair flight ----------------------------------------------
// `cells` lists the squares of a flight in climbing order; each cell is cut
// into `stair_treads` treads running toward the next cell (the last cell
// continues in the direction of the one before it; a single cell uses
// `heading`).  This is the *footprint* stair: the curved stairs of the
// original are better drawn with stairway() from map_modeller.scad.
module stair_flight(cells, heading = [0, 1])
{
    n = len(cells);
    total = n * stair_treads;
    for (i = [0 : n - 1]) {
        d = n == 1 ? heading
          : i < n - 1 ? cells[i + 1] - cells[i]
          : cells[i] - cells[i - 1];
        lo = cell_lo(cells[i]); hi = cell_hi(cells[i]);
        for (t = [0 : stair_treads - 1]) {
            f0 = t / stair_treads; f1 = (t + 1) / stair_treads;
            x0 = d[0] > 0 ? lo[0] + (hi[0] - lo[0]) * f0 : d[0] < 0 ? hi[0] - (hi[0] - lo[0]) * f1 : lo[0] + 0.4;
            x1 = d[0] > 0 ? lo[0] + (hi[0] - lo[0]) * f1 : d[0] < 0 ? hi[0] - (hi[0] - lo[0]) * f0 : hi[0] - 0.4;
            y0 = d[1] > 0 ? lo[1] + (hi[1] - lo[1]) * f0 : d[1] < 0 ? hi[1] - (hi[1] - lo[1]) * f1 : lo[1] + 0.4;
            y1 = d[1] > 0 ? lo[1] + (hi[1] - lo[1]) * f1 : d[1] < 0 ? hi[1] - (hi[1] - lo[1]) * f0 : hi[1] - 0.4;
            h = slab_thick + stair_rise * (i * stair_treads + t + 1) / total;
            translate([x0, y0, 0]) cube([x1 - x0, y1 - y0, h]);
        }
    }
}

// ---------- walls around solid cores ----------------------------------
// A room_data() with a hole in it leaves the hole's edge without walls
// (the library only walls the outer boundary).  Where the hole is a solid
// mass no room fills -- the rock inside the tower tunnels, say -- this
// draws that edge, with the floor's doors cut through it.
module wall_ring(corners, rooms)
{
    difference() {
        linear_extrude(wall_height) room_walls("ring", corners, [], wall_height);
        linear_extrude(2 * wall_height / 3) build_doors(rooms, slab_thick);
    }
}

// ---------- one call per floor ----------------------------------------
module floor_features(rooms, stacks = [], stairs = [], garderobes = [], rings = [],
                      roof = false, wall_color = "white", threedee = true, arches = [])
{
    if (threedee) {
        color("sienna")   for (a = arches) tunnel_arch_base(a[0], a[1]);
        color("sienna")   for (s = stacks) chimney_stack(s[0], s[1], hearth = !s[2] && !roof, roof = roof, depth = len(s) > 3 ? s[3] : 0.5);
        color("burlywood") for (st = stairs) stair_flight(st[0], st[1]);
        color("slategray") for (g = garderobes) garderobe(g);
        color(wall_color)  for (r = rings) wall_ring(r, rooms);
    } else {
        // flat plan: squares and ticks, in the usual map colours (hearths stop at the wall, so the wall stays visible)
        color("sienna")   for (s = stacks)
            if (s[1] % 90 != 0) {
                // corner hearth: a triangle in the corner
                let(dx = -sin(s[1]) > 0 ? 1 : -1, dy = cos(s[1]) > 0 ? 1 : -1,
                    a = cell_mid(s[0]) - [dx, dy] * real_unit / 2, L = s[3] * real_unit)
                    polygon([a, a + [dx * L, 0], a + [0, dy * L]]);
            } else
                translate(cell_mid(s[0])) rotate(s[1]) translate([-(real_unit - 4) / 2, -real_unit / 2 + wall_thick / 2]) square([real_unit - 4, (len(s) > 3 ? s[3] : 0.5) * real_unit - 2 - wall_thick / 2]);
        color("burlywood") for (st = stairs) for (c = st[0]) translate(cell_lo(c)) square(real_unit);
        color("slategray") for (g = garderobes) translate(real_point(g)) square(real_unit / 2);
        color(wall_color)  for (r = rings) room_walls("ring", r, [], 0);
    }
}
