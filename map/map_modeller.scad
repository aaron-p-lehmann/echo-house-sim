// list operations
any = function (fn, l=[])
    assert(is_list(l), str("l must be a list: ", l))
    len(l) == 0 || fn(l[0]) || any(fn, len(l) > 1 ? [for(i=[1:1:len(l)-1]) l[i]] : []);
all = function (fn, l=[])
    assert(is_list(l), str("l must be a list: ", l))
    len(l) == 0 ? true : len(l) == len([for(el=l) if(fn(el)) el]);
fold = function (fn, head, tail=[])
    assert(is_list(tail), str("tail must be a list: ", tail))
    let(new_head=(len(tail) > 0 ? fn(head, tail[0]) : head),
        new_tail=(len(tail) > 1 ? [for(i=[1:1:len(tail)-1]) tail[i]] : []))
    concat([head], (len(tail) > 0 ? fold(fn, new_head, new_tail) : []));
while = function (condition, activity, input, result=[], reversed=false)
    let(c=condition(input, result),
        a=c?activity(input, result):[],
        r=c?reversed?concat([a], result):concat(result, [a])
           :result)
    let(out=(c?
        while(condition, activity, a, r, reversed)
        : r))
    out; 
slice = function (l, pre=0, post=-1, step=1)
    assert(is_list(l))
    assert(is_num(pre))
    assert(is_num(post))
    assert(is_num(step))
    let(before=pre >= 0?pre:len(l) + pre, after=post >= 0?post:len(l) + post, out=[for(i=[before:step:after])l[i]])
    out;
enumerate = function(l, start=0, step=1)
    [for(i=[0:1:len(l)-1]) [start + step * i, l[i]]];

// create/validate object
is_point = function (pt)
    let(x=pt[0], y=pt[1], z=pt[2])
    is_num(x) && is_num(y) && (is_undef(z) || is_num(z)) && len(pt) < 4;
is_vector = function (pt)
    let(x=pt[0], y=pt[1])
    is_num(x) && is_num(y) && len(pt) == 2;
point = function (pt, validate_whole_dimensions=true)
    let(x=pt[0], y=pt[1], z=pt[2])
    assert(is_point(pt), str("point must be (num, num) or (num, num, num): ", pt))
    assert(!validate_whole_dimensions ||
           floor(x) == x &&
           floor(y) == y &&
           (is_undef(z) || floor(z) == z), str("Points must be on whole numbers: ", pt))
    [x, y, is_undef(z) ? 0 : z];
is_door = function (d)
    let(pt=d[0], width=d[1], is_vertical=d[2])
    is_point(pt) && is_num(width) && (is_undef(is_vertical) || is_bool(is_vertical)) && len(d) < 4;
make_door = function (d)
    let(pt=d[0], width=d[1], is_vertical=d[2])
    assert(is_door(d), str("d must be (point, num) or (point, num, bool): ", d))
    [point(pt, false), width, is_undef(is_vertical) ? true : is_vertical];
is_circle = function (c)
    let(center=c[0], radius=c[1])
    is_num(radius) && is_point(center) && len(c) == 2;
circle = function (c)
    assert(is_circle(c), str("circle must be (point, num): ", c))
    let(center=point(c[0], false),
        radius=c[1])
    [point(center, false), radius];
is_label = function (l)
    let(text=l[0],pt=l[1])
    is_string(text) && is_point(pt) && len(l) == 2;
make_label = function (l)
    let(text=l[0],pt=l[1])
    assert(is_label(l), str("label must be (string, point): ", l))
    [text, point(pt, false)];

is_path = function (p) is_list(p) && all((function (pt) is_point(pt) || is_circle(pt)), p);

path = function (h, t, validate_whole_dimensions=true)
    let(head=point(h, validate_whole_dimensions), tail=[for(vec=t) point(vec, validate_whole_dimensions)])
    fold(function (x, y) x + y, head, tail);

is_texture = function (tex) is_list(tex) && is_function(tex[0]) && is_list(tex[1]) && len(tex);

get_vectors = function (points)
    !(is_list(points) &&
    len(points) >= 2 && all(is_point, points)) ?
        [] :
        let(round_trip=concat(points, [points[0]]))
        [for(i=[1:1:len(round_trip)-1]) round_trip[i]-round_trip[i-1]];

room_data = function (name, corners=[], circles=[], doors=[], holes=[], label_=[], has_walls=true, translate_ammount=[0, 0, 0], inside_textures=[], outside_textures=[])
    assert(is_string(name), str("Name must be a string: ", name))
    assert(is_list(inside_textures) && all(function (x) is_texture(x), inside_textures), "inside_textures must be a list of textures")
    assert(is_list(outside_textures) && all(function (x) is_texture(x), outside_textures), "outside_textures must be a list of textures")
    assert(is_list(corners), str("corners must be a list: ", corners))
    assert(is_list(circles), str("circles must be a list: ", circles))
    assert(is_list(doors), str("doors must be a list: ", doors))
    assert(is_list(holes), str("holes must be a list: ", holes))
    assert(is_list(label_), str("label_ must be a list: ", label_))
    assert((len(circles) > 0 && all(is_circle, circles)) || (
        len(corners) > 2 && all(is_point, corners)), 
        str("Either 3 or more corners or 1 or more circles: corners(",
            corners, "), circles(", circles, ")"))
    assert(is_bool(has_walls), str("has_walls must be boolean: ", has_walls))
    assert(label_ == [] || is_label(label_), str("label_ must be an empty list or a label: ", label_))
    let(corners_2d=[for(c=corners) [c[0], c[1]]],
        start=corners_2d[0],
        real_corners=[for(rc=corners_2d) let(rp=real_point(rc)) [rp[0], rp[1]]],
        route=get_vectors(corners_2d),
        inside_wall=offset(real_corners, route, -1 * wall_thick / 2),
        outside_wall=offset(real_corners, route, wall_thick / 2))
    [name,
     [for(corn=corners) point(corn)],
     [for(circ=circles) circle(c=circ)],
     [for(door=doors) make_door(door)],
     [for(hole=holes) [for(pt=hole) point(pt, false)]],
      label_, has_walls, point(translate_ammount, false),
      inside_wall, outside_wall, inside_textures, outside_textures];

// accessors
location = function (obj)
    assert(is_door(obj) || is_circle(obj) || is_label(obj), str("obj must be a door, a circle, or a label: ", obj))
    is_label(obj) ? obj[1] : obj[0];
label_text = function (obj)
    assert(is_label(obj), str("obj must be a label: ", obj))
    obj[0];
radius = function (obj)
    assert(is_circle(obj), str("obj must be a circle: ", obj))
    obj[1];
width = function (obj)
    assert(is_door(obj), str("obj must be a door: ", obj))
    obj[1];
faces_vertical = function (obj)
    assert(is_door(obj), str("obj must be a door: ", obj))
    obj[2];
name = function (obj) obj[0];
corners = function (obj) obj[1];
circles = function (obj) obj[2];
doors = function (obj) obj[3];
holes = function (obj) obj[4];
label = function (obj) obj[5];
has_walls = function (obj) obj[6];
translate_ammount = function (obj) obj[7];
inside_corners = function (obj) obj[8];
outside_corners = function (obj) obj[9];
inside_textures = function (obj) obj[10];
outside_textures = function (obj) obj[11];
texture_function = function (obj)
    assert(is_texture(obj), str("obj must be a texture: ", obj))
    obj[0];
z_range = function (obj)
    assert(is_texture(obj), str("obj must be a texture: ", obj))
    obj[1];

// discover the points of the inside and outside of a wall
find_unit_vector = function (v) v / norm(v);

// Outward normal of an edge vector, assuming the polygon is wound
// counter-clockwise. If your points are clockwise, "outside" and
// "inside" will be swapped — either flip this rotation ([-e[1], e[0]])
// or negate distance.
edge_normal = function (edge) find_unit_vector([edge[1], -1 * edge[0]]);

// Offset one vertex.
//
// points: the polygon points
// vectors: vectors from each point to the next point
// i: vertex index
// distance: positive = outside, negative = inside
offset_vertex = function (points, vectors, i, distance)
    let (
        count = len(points),
        n_prev = edge_normal(vectors[(i - 1 + count) % count]),
        n_next = edge_normal(vectors[i]),
        // -> 0 as the two edges approach a 180° hairpin turn; guard
        // against dividing by ~0 if your input can produce that.
        denom = 1 + n_prev * n_next
    )
    points[i] + distance * (n_prev + n_next) / denom;

// Checks that offsetting edge i didn't reverse its direction relative
// to the original polygon edge — a reversed edge means the offset
// distance exceeded that edge's local feature width and the boundary
// folded over itself.
edge_survived_offset = function (offset_points, vectors, i, count)
    (offset_points[(i + 1) % count] - offset_points[i]) * vectors[i] > 0;

offset = function (points, vectors, distance)
    assert(is_list(points) && all(is_point, points), str("points must be a list of points: ", points))
    assert(is_list(vectors) && all(is_vector, vectors), str("vectors must be a list of vectors: ", vectors))
    assert(is_num(distance), str("distance must be a number: ", distance))
    let(
        count = len(points),
        offset_points = [for (i = [0:1:count - 1]) let (pt = offset_vertex(points, vectors, i, distance)) [pt[0], pt[1]]],
        flipped = [for (i = [0:1:count - 1]) if (!edge_survived_offset(offset_points, vectors, i, count)) i]
    )
//    assert(
//        len(flipped) == 0,
//        str(
//            "offset(): distance ", distance, " exceeds a local feature width — ",
//            "edge(s) at index/indices ", flipped, " collapsed or reversed, producing self-intersecting geometry"
//        )
//    )
    offset_points;

// conversion from grid lengths to millimeters
squares_to_mm = function (sq)
    assert(is_num(sq) && sq >= 0, str("sq must not be a negative number: ", sq))
    sq * real_unit + floor(max(sq-1,0)) * real_wire_unit;

real_point = function (p)
    let(pt=point(p, false))
    [pt[0] != 0 ? pt[0]/abs(pt[0]) * squares_to_mm(abs(pt[0])) : 0,
     pt[1] != 0 ? pt[1]/abs(pt[1]) * squares_to_mm(abs(pt[1])) : 0,
     pt[2] != 0 ? pt[2]/abs(pt[2]) * squares_to_mm(abs(pt[2])) : 0];

real_path = function (p)
    assert(is_path(p), str("p must be a path: ", p))
    [for(pt=p) real_point(pt)];

length_point_to_origin = function (p)
    let(pt=real_point(p))
    norm(pt);

// rendering modules
module door(dr, z=slab_thick)
{
    grid_location = location(dr);
    transpose = faces_vertical(dr) ? [width(dr)/2, 0, 0] : [0, width(dr)/2, 0];
    real_location = real_point(grid_location) + [0, 0, z] + transpose;
    real_width = length_point_to_origin(transpose * 2);
    translate(real_location) {
        door_square = [
            faces_vertical(dr) ? real_width : 3 * (wall_thick + .5),
            faces_vertical(dr) ? 3 * (wall_thick + .5) : real_width];
        square(door_square, center=true);
    }
}

module room_footprint(name, r=[], c=[], h=[])
{
    difference() {
        union() {
            for(el=c) {
                center=point(el[0], false);
                radius=el[1];
                tangent=point(center + [radius, 0, 0], false);
                real_tangent=real_point(tangent);
                real_center=real_point(center);
                real_radius=norm(real_tangent - real_center);
                translate(real_center) circle(real_radius, $fn=128);
            }
            if(len(r) > 0) {
                corners = [for(corner=r) [real_point(corner)[0], real_point(corner)[1]]];
                polygon(corners);
            }
        }
        for (hole=h) {
            if (len(hole) > 0) {
                corners = [for(corner=hole) [real_point(corner)[0], real_point(corner)[1]]];
                polygon(corners);
            }
        }
    }
}

module room_walls(name, r, c, h)
{
    difference() {
        offset(delta=wall_thick/2) room_footprint(name, r, c);
        offset(delta=-1 * wall_thick/2) room_footprint(name, r, c);
    }
}

module floor_labels(l)
{
    for(lb=l)
    {
        if(is_label(lb)) {
            real_location=real_point(location(lb));
            label_location = [real_location[0], real_location[1], real_location[2]];
            translate(label_location) text(text=label_text(make_label(lb)), size=real_unit, valign=[slab_thick + label_depth, "bottom"]);
        }
    }
}

module grid(width, height)
{
    assert(is_num(width) && abs(width) == width, str("width must be a positive number: ", width));
    assert(is_num(height) && abs(height) == height, str("height must be a positive number: ", height));
    // grid_start_x (optional, set in a layout file) is how many squares west of the origin
    // the plan reaches, as a negative number; unset, the grid starts at the origin as before
    west = is_undef(grid_start_x) ? 0 : min(0, grid_start_x);
    union() {
        for(x=[west+1:1:width]) {
            translate([squares_to_mm(x) + real_wire_unit/2, 0, 0])
            square([real_wire_unit, squares_to_mm(height)]);
        }
        for(y=[1:1:height]) {
            translate([west * real_unit, squares_to_mm(y) + real_wire_unit/2, 0])
            square([squares_to_mm(width - west), real_wire_unit]);
        }
    }
}

module build_floor(rooms) 
{
    for(rm=rooms)
    {
        translate(translate_ammount(rm)) room_footprint(name(rm), corners(rm), circles(rm), holes(rm));
    }
}

module build_walls(rooms)
{
    translate([0, 0, 0]) {
        for(rm=rooms)
        {
            if(has_walls(rm))
            {
                translate(translate_ammount(rm)) room_walls(name(rm), corners(rm), circles(rm), wall_height);
            }
        }
    }
}

module build_doors(rooms, z)
{
    for(rm=rooms) for(d=doors(rm)) door(d, z);
}

module make_grid(x, y, rooms, grid_color="gray", build_grid=true, cut_doors=false)
{
    color(grid_color) {
        for(rm=rooms)
        {
            intersection () {
                room_footprint(name(rm), corners(rm), circles(rm), holes(rm));
                if(build_grid) difference() {
                    grid(x, y);
                    // in 2D, keep the grid out of doorways so they read as openings
                    if(cut_doors) build_doors(rooms, 0);
                }
            }
        }
        floor_labels([for(rm=rooms) label(rm)]);
    }
}

// ---------------------------------------------------------------------
// Windows.  A window is a glazed gap in an exterior wall (a door is a plain gap),
// given in squares:
//   ["H", y, x0, x1, type]            in an east-west wall at y, from x0 to x1
//   ["V", x, y0, y1, type]            in a north-south wall at x, from y0 to y1
//   ["A", cx, cy, r, a0, a1, type]    in the curved wall of the circle centred (cx,cy), radius r,
//                                     from angle a0 to a1 (degrees, 0 = east, counter-clockwise)
// type: "slit" (arrow slit), "glass" (glazing between mullions), "stained" (lancet stained glass)
// Pass them to build(..., windows=[...]).  In 2D a window is a gap in the wall with a coloured
// line across it; in 3D the wall is cut between sill and head and a translucent pane fills it.
// ---------------------------------------------------------------------
function wtype(w) = w[len(w) - 1];
function wreal(p) = real_point([p[0], p[1], 0]);
function wa(w) = w[0] == "H" ? wreal([w[2], w[1]]) : wreal([w[1], w[2]]);
function wb(w) = w[0] == "H" ? wreal([w[3], w[1]]) : wreal([w[1], w[3]]);
function wlen(w) = norm(wb(w) - wa(w));
function wmid(w) = (wa(w) + wb(w)) / 2;
function arc_centre(w) = wreal([w[1], w[2]]);
function arc_radius(w) = norm(wreal([w[1] + w[3], w[2]]) - wreal([w[1], w[2]]));
function win_sill(t) = t == "stained" ? 10 : t == "glass" ? slab_thick + 2.5 : slab_thick + 8;   // z of the sill
function win_head(t) = t == "stained" ? 27 : t == "glass" ? wall_height - 3.5 : 27;               // z of the head
function win_peak(t) = wall_height - 2.5;                                                        // stained glass points up to here
function win_colour2d(t) = t == "stained" ? "darkorchid" : "deepskyblue";
function win_line2d(t) = t == "stained" ? 1.4 : 0.8;
function win_colour3d(t) = t == "stained" ? [0.55, 0.15, 0.75, 0.75] : [0.6, 0.85, 1, 0.4];

module window_place(w)   // origin at the middle of the window, x along the wall, y across it
{
    if (w[0] == "H") translate(wmid(w)) children();
    else translate(wmid(w)) rotate(90) children();
}

module window_profile(t, L)   // 2D, x along the wall, y = height
{
    z0 = win_sill(t); z1 = win_head(t);
    if (t == "stained") polygon([[-L/2, z0], [L/2, z0], [L/2, z1], [0, win_peak(t)], [-L/2, z1]]);
    else translate([-L/2, z0]) square([L, z1 - z0]);
}

module arc_plan(w, half)   // 2D band of the curved wall between the window's angles
{
    c = arc_centre(w); R = arc_radius(w); n = max(2, ceil((w[5] - w[4]) / 4));
    polygon(concat(
        [for (i = [0:n]) let(a = w[4] + (w[5] - w[4]) * i / n) c + (R + half) * [cos(a), sin(a)]],
        [for (i = [n:-1:0]) let(a = w[4] + (w[5] - w[4]) * i / n) c + (R - half) * [cos(a), sin(a)]]));
}

module window_cuts(windows, threedee)
{
    for (w = windows) {
        t = wtype(w);
        if (w[0] == "A") {
            if (threedee) translate([0, 0, win_sill(t)]) linear_extrude(height = win_head(t) - win_sill(t)) arc_plan(w, wall_thick/2 + 1);
            else arc_plan(w, wall_thick/2 + 0.5);
        } else {
            if (threedee) window_place(w) rotate([90, 0, 0]) linear_extrude(height = wall_thick + 3, center = true) window_profile(t, wlen(w));
            else window_place(w) square([wlen(w), wall_thick + 1], center = true);
        }
    }
}

module window_panes(windows, threedee)
{
    for (w = windows) {
        t = wtype(w);
        if (!threedee) {
            color(win_colour2d(t)) {
                if (w[0] == "A") arc_plan(w, win_line2d(t) / 2);
                else window_place(w) square([wlen(w), win_line2d(t)], center = true);
            }
        } else if (w[0] == "A") {
            color(win_colour3d(t)) translate([0, 0, win_sill(t)]) linear_extrude(height = win_head(t) - win_sill(t)) arc_plan(w, 0.3);
        } else {
            L = wlen(w); z0 = win_sill(t); z1 = win_head(t);
            window_place(w) rotate([90, 0, 0]) {
                color(win_colour3d(t)) linear_extrude(height = 0.6, center = true) window_profile(t, L);
                if (t == "stained") color([0.15, 0.1, 0.2]) linear_extrude(height = 0.9, center = true)
                    intersection() {
                        window_profile(t, L);
                        union() {
                            for (u = [-L/4, 0, L/4]) translate([u - 0.3, z0]) square([0.6, wall_height]);
                            for (k = [1:4]) translate([-L/2, z0 + k * (z1 - z0) / 5 - 0.3]) square([L, 0.6]);
                        }
                    }
            }
        }
    }
}

module build(x, y, rooms, wall_color="white", floor_color="gray", grid_color="blue", threedee=true, build_grid=true, windows=[])
{
    // floor and grid
    if(threedee) {
        difference() {
            echo("3D");
            color(floor_color) linear_extrude(height=slab_thick) build_floor(rooms);
            translate([0, 0, slab_thick - real_wire_unit]) linear_extrude(height=slab_thick) make_grid(x, y, rooms);
        }
    }
    else {
        echo("2D");
        color(grid_color) make_grid(x, y, rooms, build_grid=build_grid, cut_doors=true);
    }

    // walls and doors
    color(wall_color) {
        if(threedee) {
            difference() {
                linear_extrude(height=wall_height) build_walls(rooms);
                linear_extrude(height=2*wall_height/3) build_doors(rooms, slab_thick);
                window_cuts(windows, true);
            }
        } else {
            difference() {
                build_walls(rooms);
                build_doors(rooms, 0);
                window_cuts(windows, false);
            }
        }
    }
    window_panes(windows, threedee);
}

step_angle = function (step_depth, flight_distance, turn_angle)
    assert(is_num(flight_distance) && flight_distance > 0, str("flight_distance must be a number greater than 0: ", flight_distance))
    assert(is_num(step_depth) && step_depth > 0, str("step_depth must be a number greater than 0: ", step_depth))
    assert(is_num(turn_angle) && turn_angle >= -180 && turn_angle <= 180,
           str("turn_angle must be a number from -180 to 180: ", turn_angle))
    2 * asin((step_depth / flight_distance) * sin(turn_angle / 2));

flight_arc = function(flight_angle, start_heading, flight_distance, step_depth, arc_coeffient)
    let(angle_delta = step_angle(step_depth, flight_distance, arc_coeffient * (flight_angle - start_heading)))
    while(
        condition=(function (args, result)
            let(heading=args[0], distance_travelled = len(result) * step_depth)
            (angle_delta < 0 ? heading > flight_angle : heading < flight_angle) || flight_distance > distance_travelled),
        activity=(function (args, result)
            let(heading=args[0])
            [heading + angle_delta, [heading, [sin(heading), cos(heading)]]]),
        input=[start_heading, []]);

flight_path = function (flight_vector, step_depth, start_heading=0)
    assert(is_vector(flight_vector), str("flight_vector must be a vector: ", flight_vector))
    assert(is_num(step_depth) && step_depth > 0, str("step_depth must be a number greater than 0: ", step_depth))
    assert(is_num(start_heading) && start_heading >= -180 && start_heading <= 180,
           str("start_heading must be a number from -180 to 180: ", start_heading))
    let(flight_angle=atan2(flight_vector[0], flight_vector[1]),
        turn_angle=flight_angle - start_heading,
        arc_distance = norm(flight_vector) / (2 * cos(flight_angle / 4)),
        start_path = flight_arc(start_heading + turn_angle, start_heading, step_depth, arc_distance, 1.5),
        end_path = flight_arc(flight_angle, start_heading + turn_angle, step_depth, arc_distance, -0.5))
    concat(start_path, end_path);

module stairway(flights, step_depth=.1, start_angle=0, continuous=true, end_angle=undef)
{
    assert(is_num(step_depth) && step_depth > 0, str("step_depth must be a number greater than 0: ", step_depth));
    assert(is_num(start_angle) && start_angle >= -180 && start_angle <= 180,
           str("start_angle must be a number from -180 to 180: ", start_angle));
    assert(is_bool(continuous));
    real_depth = squares_to_mm(step_depth);
    flights_path = slice(path([0,0], flights), pre=1);
    real_flights = [for(r_p=real_path(flights_path)) [r_p[0], r_p[1]]];
    flights_with_headings = [for(i=[0:1:len(real_flights)-1]) [
        i>0 ? continuous ? atan2(real_flights[i-1][0], real_flights[i-1][1])
                         : atan2(real_flights[i][0], real_flights[i][1])
            : start_angle, real_flights[i]]];
    stairway_path = [for(flight=enumerate(flights_with_headings))
                     for(f_p=flight_path(flight[1][1],
                                         real_depth,
                                         flight[1][0])) f_p[1]];
    real_height = (wall_height + slab_thick) / len(stairway_path);
    for(i=[0:1:len(stairway_path)-1])
    {
        heading = stairway_path[i][0];
        last_center = i>0?concat(real_depth * stairway_path[i-1][1] * (i-1), [0]):[0,0,0];
        center = concat(real_depth * stairway_path[i][1] * i, [0]);
        linear_extrude(height=real_height * (i+1))
            translate(center) rotate(180 - heading)
                square([real_unit, real_depth]);
    }
}
