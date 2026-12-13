// =====================================================================
// Echo House -- ANTIQUITY layout (the medieval castle, before the collapse).
//
// Built with map_modeller.scad, same conventions as
// echo_house_original_layout.scad: one room_data() per room, a floor is a
// list of rooms, build() draws the slab, the embossed grid, the embossed
// room numbers and the walls with their doors.
//
// New here (see echo_house_features.scad): chimney stacks with hearths,
// stairs, garderobes, and walls around solid cores.
//
// Numbering follows Echo_House_Room_Directory_Antiquity.md.  Rooms 1, 19, 30
// and 31 of the present-day house do not exist in antiquity.
//
// Render one floor:   openscad -D 'FLOOR="first"' echo_house_antiquity_layout.scad
//   FLOOR = "basement" | "first" | "second" | "third" | "roofs"
// Flat 2-D plan view: add -D FLAT=true.   Without FLOOR all floors are tiled.
// Rooms whose numbers are too wide to fit (closets, 1-square rooms) are left
// unnumbered, as the exemplar does for its closets.
// =====================================================================
real_unit      = 25.4;   // mm per 5-ft square
real_wire_unit = 1.5;
wall_thick     = real_wire_unit;
wall_height    = 34;
jam_depth      = 2;
slab_thick     = 3 * real_wire_unit;
label_depth    = real_wire_unit;
slab_margin    = 20;
cutter_margin  = 6;
$fn = 32;

grid_w = 42;   // squares, east to west
grid_h = 26;   // squares, north to south

include <map_modeller.scad>
include <echo_house_features.scad>

// ---------------------------------------------------------------------
// Antiquity room outlines, doors, labels and features.
//
// Every room is defined from the corners of rooms around it, the way the
// original-layout file does it: a corner shared with an earlier room is that
// room's corner, and any other corner is an offset from the nearest shared one.
// Move or resize a room and everything built from its corners follows.
// Doors, labels, hearths, stairs and holes hang off the corners of the room
// they belong to.  Each floor's one free-standing "anchor" room is written with
// path(); the towers on the other floors are the same outline as the first-floor towers.
// y runs south.  1 square = 5 ft.
// ---------------------------------------------------------------------

// =====================================================================
// First floor
// =====================================================================
f1_ne_tower_ground_level_5a_corners = path([12,12], [[-4,0], [0,-4], [4,0]]);   // anchor of the First floor plan
f1_ne_tower_ground_level_5a_label = ["5a", f1_ne_tower_ground_level_5a_corners[1] + [1.08,-0.98]];
f1_ne_tower_ground_level_5a_doors = [[f1_ne_tower_ground_level_5a_corners[0] + [0,-1.45], 0.9, false]];
f1_ne_tower_ground_level_5a_holes = [path(f1_ne_tower_ground_level_5a_corners[2] + [1,1], [[2,0], [0,2], [-2,0]])];

f1_vest_4_corners = path(f1_ne_tower_ground_level_5a_corners[0], [[0,-2], [2,0], [0,1], [1,0], [0,1]]);
f1_vest_4_label = ["4", f1_vest_4_corners[1] + [0.58,0.02]];
f1_vest_4_doors = [[f1_vest_4_corners[0] + [1.25,0], 0.5],
    f1_ne_tower_ground_level_5a_doors[0]];

f1_coat_closet_2a_corners = concat([f1_vest_4_corners[4], f1_vest_4_corners[3]], path(f1_vest_4_corners[2], [[1,0]]));
f1_coat_closet_2a_doors = [[f1_coat_closet_2a_corners[3] + [0,0.5], 0.5, false]];

f1_hallway_41_corners = path(f1_vest_4_corners[5], [[0,1], [-1,0], [0,5], [-4,0], [0,-1], [3,0], [0,-5]]);
f1_hallway_41_label = ["41", f1_hallway_41_corners[7] + [0.08,0.02]];
f1_hallway_41_doors = [[f1_hallway_41_corners[3] + [-0.75,0], 0.5],
    [f1_hallway_41_corners[0] + [0,0.25], 0.5, false],
    [f1_hallway_41_corners[2] + [0,0.25], 0.5, false],
    f1_vest_4_doors[0],
    [f1_hallway_41_corners[3] + [0,-1.75], 0.5, false],
    [f1_hallway_41_corners[5] + [0,0.25], 0.5, false]];

f1_bath_6_corners = concat([f1_hallway_41_corners[6]], path(f1_hallway_41_corners[5], [[0,-5]]), [f1_hallway_41_corners[7]]);
f1_bath_6_label = ["6", f1_bath_6_corners[2] + [1.08,2.02]];
f1_bath_6_doors = [[f1_bath_6_corners[1] + [0,-1.25], 0.5, false]];

f1_chapel_7_corners = concat([f1_hallway_41_corners[4]], path(f1_hallway_41_corners[3], [[0,3], [-4,0]]));
f1_chapel_7_label = ["7", f1_chapel_7_corners[0] + [1.58,1.02]];
f1_chapel_7_doors = [f1_hallway_41_doors[0],
    [f1_chapel_7_corners[3] + [1.25,0], 0.5]];

f1_foyer_2_corners = concat([f1_hallway_41_corners[1]], path(f1_coat_closet_2a_corners[3], [[2,0], [0,3]]));
f1_foyer_2_label = ["2", f1_foyer_2_corners[1] + [0.08,1.02]];
f1_foyer_2_doors = [f1_hallway_41_doors[1],
    [f1_foyer_2_corners[0] + [0.05,0], 0.9],
    [f1_foyer_2_corners[2] + [0,0.25], 0.5, false],
    [f1_foyer_2_corners[1] + [0.55,0], 0.9],
    f1_coat_closet_2a_doors[0]];

f1_waiting_room_3_corners = concat([f1_hallway_41_corners[2]], path(f1_foyer_2_corners[3], [[0,3], [-3,0]]));
f1_waiting_room_3_label = ["3", f1_waiting_room_3_corners[0] + [1.08,1.02]];
f1_waiting_room_3_doors = [f1_hallway_41_doors[2],
    [f1_waiting_room_3_corners[3] + [1.05,0], 0.9],
    f1_foyer_2_doors[1],
    [f1_waiting_room_3_corners[2] + [0,-0.75], 0.5, false]];

f1_great_chamber_8_corners = concat([f1_waiting_room_3_corners[3]], path(f1_waiting_room_3_corners[2], [[0,3], [1,0], [0,3], [-4,0]]));
f1_great_chamber_8_label = ["8", f1_great_chamber_8_corners[2] + [-1.92,-0.98]];
f1_great_chamber_8_doors = [f1_hallway_41_doors[4],
    f1_waiting_room_3_doors[1],
    [f1_great_chamber_8_corners[1] + [0,0.25], 0.5, false],
    [f1_great_chamber_8_corners[4] + [0,-0.75], 0.5, false]];

f1_hall_9_corners = concat([f1_great_chamber_8_corners[2]], path(f1_waiting_room_3_corners[1], [[1,0], [0,4], [1,0], [0,2]]));   // narrowed to one square where it gives a column to the great hall (11)
f1_hall_9_label = ["9", f1_hall_9_corners[0] + [0.58,-2.98]];
f1_hall_9_doors = [f1_great_chamber_8_doors[2],
    [f1_hall_9_corners[5] + [-0.75,0], 0.5],
    f1_waiting_room_3_doors[3],
    [f1_hall_9_corners[2] + [0,2.05], 0.9, false],   // pocket door to the great hall, south of the A7 hearth
    [f1_hall_9_corners[5] + [0,-0.75], 0.5, false],
    [f1_hall_9_corners[2] + [-0.25,0], 0.5]];   // trophy room, beside the A7 hearth

f1_trophy_6_corners = concat([f1_hall_9_corners[1] + [2,0], f1_foyer_2_corners[3]], path(f1_foyer_2_corners[2], [[2,0]]));
f1_trophy_6_label = ["6", f1_trophy_6_corners[2] + [0.58,1.02]];
f1_trophy_6_doors = [f1_hall_9_doors[5],
    f1_foyer_2_doors[2]];

f1_closet_9a_corners = concat([f1_great_chamber_8_corners[3]], path(f1_hall_9_corners[5], [[0,2], [-1,0]]));
f1_closet_9a_doors = [f1_hall_9_doors[1]];

f1_closet_8a_corners = concat([f1_great_chamber_8_corners[4], f1_closet_9a_corners[3]], path(f1_closet_9a_corners[2], [[0,1]]));
f1_closet_8a_doors = [f1_great_chamber_8_doors[3]];

f1_stair_hall_42_corners = concat([f1_closet_8a_corners[3]], path(f1_closet_9a_corners[1], [[3,0], [0,3]]));
f1_stair_hall_42_doors = [[f1_stair_hall_42_corners[1] + [0.25,0], 0.5],
    [f1_stair_hall_42_corners[1] + [0.7,0], 1.6]];

f1_serving_pantry_10_corners = concat([f1_stair_hall_42_corners[2]], path(f1_stair_hall_42_corners[1], [[0,-2], [3,0]]));
f1_serving_pantry_10_label = ["10", f1_serving_pantry_10_corners[2] + [0.08,0.02]];
f1_serving_pantry_10_doors = [f1_hall_9_doors[4],
    [f1_serving_pantry_10_corners[2] + [0.25,0], 0.5],
    f1_stair_hall_42_doors[0],
    f1_stair_hall_42_doors[1],
    [f1_serving_pantry_10_corners[3] + [0,0.5], 0.5, false]];

f1_great_hall_11_corners = concat([f1_serving_pantry_10_corners[3], f1_hall_9_corners[3]], path(f1_hall_9_corners[2], [[4,0]]));   // 4 x 4: takes a column from hall 9
f1_great_hall_11_label = ["11", f1_great_hall_11_corners[2] + [1.58,1.02]];
f1_great_hall_11_doors = [f1_hall_9_doors[3],
    f1_serving_pantry_10_doors[1],
    [f1_great_hall_11_corners[2] + [1.5,0], 0.8],   // stage: the wide opening, east of the A8 chimney (door points are centres)
    [f1_great_hall_11_corners[3] + [-0.5,0], 0.5],   // stage: the musicians' normal door, west of the A8 chimney
    [f1_great_hall_11_corners[3] + [0,0.25], 0.5, false]];

f1_stage_12_corners = concat([f1_great_hall_11_corners[3], f1_trophy_6_corners[0]], path(f1_trophy_6_corners[3], [[3,0]]));
f1_stage_12_label = ["12", f1_stage_12_corners[2] + [0.58,0.02]];
f1_stage_12_doors = [f1_great_hall_11_doors[2],
    f1_great_hall_11_doors[3]];

f1_great_kitchen_43_corners = path(f1_stair_hall_42_corners[3], [[0,-8], [8,0], [0,8]]);
f1_great_kitchen_43_label = ["43", f1_great_kitchen_43_corners[1] + [3.08,3.02]];
f1_great_kitchen_43_doors = [f1_serving_pantry_10_doors[4],
    [f1_great_kitchen_43_corners[3] + [0,-2.75], 0.5, false],
    [f1_great_kitchen_43_corners[1] + [0.75,0], 0.5],
    [f1_great_kitchen_43_corners[2] + [-3.25,0], 0.5]];

f1_noble_parlor_32_corners = path(f1_chapel_7_corners[3], [[-6,0], [0,-6], [6,0]]);
f1_noble_parlor_32_label = ["32", f1_noble_parlor_32_corners[2] + [2.08,2.02]];
f1_noble_parlor_32_doors = [f1_bath_6_doors[0],
    f1_hallway_41_doors[5],
    [f1_noble_parlor_32_corners[1] + [0,-1.75], 0.5, false],
    [f1_noble_parlor_32_corners[2] + [0,1.25], 0.5, false],
    [f1_noble_parlor_32_corners[2] + [1.25,0], 0.5],
    [f1_noble_parlor_32_corners[3] + [-1.75,0], 0.5]];

f1_guest_d_36_corners = concat(path(f1_noble_parlor_32_corners[3], [[-3,0], [0,-3]]), [f1_bath_6_corners[2]]);
f1_guest_d_36_label = ["36", f1_guest_d_36_corners[2] + [1.08,1.02]];
f1_guest_d_36_doors = [f1_noble_parlor_32_doors[5]];

f1_guest_c_35_corners = concat([f1_guest_d_36_corners[1]], path(f1_noble_parlor_32_corners[2], [[0,-3]]), [f1_guest_d_36_corners[2]]);
f1_guest_c_35_label = ["35", f1_guest_c_35_corners[2] + [1.08,1.02]];
f1_guest_c_35_doors = [f1_noble_parlor_32_doors[4]];

f1_prep_44_corners = path(f1_great_kitchen_43_corners[3], [[0,-6], [4,0], [0,6]]);
f1_prep_44_label = ["44", f1_prep_44_corners[1] + [1.08,2.02]];
f1_prep_44_doors = [f1_great_kitchen_43_doors[1],
    [f1_prep_44_corners[1] + [1.75,0], 0.5]];

f1_wash_up_45_corners = concat([f1_prep_44_corners[2]], path(f1_prep_44_corners[1], [[0,-3], [4,0]]));
f1_wash_up_45_label = ["45", f1_wash_up_45_corners[2] + [1.08,1.02]];
f1_wash_up_45_doors = [f1_prep_44_doors[1],
    [f1_wash_up_45_corners[2] + [0,0.25], 0.5, false]];

f1_servants_hall_47_corners = path(f1_great_kitchen_43_corners[2], [[-6,0], [0,-8], [6,0]]);
f1_servants_hall_47_label = ["47", f1_servants_hall_47_corners[2] + [2.08,3.02]];
f1_servants_hall_47_doors = [f1_great_kitchen_43_doors[3],
    f1_wash_up_45_doors[1],
    [f1_servants_hall_47_corners[1] + [0,-1.25], 0.5, false],
    [f1_servants_hall_47_corners[0] + [0,-1.75], 0.5, false]];

f1_serv_46_corners = concat([f1_servants_hall_47_corners[1]], path(f1_great_kitchen_43_corners[1], [[0,-2], [2,0]]));
f1_serv_46_label = ["46", f1_serv_46_corners[2] + [0.08,0.02]];
f1_serv_46_doors = [f1_great_hall_11_doors[4],
    f1_great_kitchen_43_doors[2],
    f1_servants_hall_47_doors[2]];

f1_men_s_quarters_48_corners = path(f1_servants_hall_47_corners[3], [[6,0], [0,6], [-6,0]]);
f1_men_s_quarters_48_label = ["48", f1_men_s_quarters_48_corners[0] + [1.08,2.02]];
f1_men_s_quarters_48_doors = [[f1_men_s_quarters_48_corners[3] + [2.25,0], 0.5]];

f1_service_hall_49_corners = concat(path(f1_men_s_quarters_48_corners[2], [[0,2], [-1,0], [0,-1]]), [f1_wash_up_45_corners[2], f1_men_s_quarters_48_corners[3]]);
f1_service_hall_49_label = ["49", f1_service_hall_49_corners[5] + [1.58,0.02]];
f1_service_hall_49_doors = [f1_servants_hall_47_doors[3],
    f1_men_s_quarters_48_doors[0]];

f1_closet_10a_corners = path(f1_stair_hall_42_corners[1], [[1,0], [0,1], [-1,0]]);
f1_closet_10a_doors = [f1_stair_hall_42_doors[0]];

f1_tower_38b_corners = path(f1_noble_parlor_32_corners[0], [[0,4], [-4,0], [0,-4]]);
f1_tower_38b_label = ["38b", f1_tower_38b_corners[2] + [1.08,-0.98]];
f1_tower_38b_holes = [path(f1_tower_38b_corners[3] + [1,1], [[2,0], [0,2], [-2,0]])];

f1_priest_37_corners = path(f1_chapel_7_corners[3], [[3,0], [0,3], [-3,0]]);
f1_priest_37_label = ["37", f1_priest_37_corners[0] + [1.08,1.02]];
f1_priest_37_doors = [f1_chapel_7_doors[1]];

f1_tower_39b_corners = path(f1_prep_44_corners[3], [[0,-4], [4,0], [0,4]]);
f1_tower_39b_label = ["39b", f1_tower_39b_corners[0] + [1.08,-0.98]];
f1_tower_39b_holes = [path(f1_tower_39b_corners[1] + [1,1], [[2,0], [0,2], [-2,0]])];

f1_tower_40b_corners = path(f1_men_s_quarters_48_corners[1], [[4,0], [0,4], [-4,0]]);
f1_tower_40b_label = ["40b", f1_tower_40b_corners[3] + [1.08,-0.98]];
f1_tower_40b_holes = [path(f1_tower_40b_corners[0] + [1,1], [[2,0], [0,2], [-2,0]])];

f1_guest_a_33_corners = path(f1_noble_parlor_32_corners[1], [[-3,0], [0,-3], [3,0]]);
f1_guest_a_33_label = ["33", f1_guest_a_33_corners[2] + [0.58,1.02]];
f1_guest_a_33_doors = [f1_noble_parlor_32_doors[2]];

f1_guest_b_34_corners = concat([f1_guest_a_33_corners[3]], path(f1_guest_a_33_corners[2], [[0,-3]]), [f1_noble_parlor_32_corners[2]]);
f1_guest_b_34_label = ["34", f1_guest_b_34_corners[2] + [0.58,1.02]];
f1_guest_b_34_doors = [f1_noble_parlor_32_doors[3]];

first_floor = [
    room_data(name="f1_chapel_7",
        corners=f1_chapel_7_corners,
        label_=f1_chapel_7_label,
        doors=f1_chapel_7_doors),
    room_data(name="f1_priest_37",
        corners=f1_priest_37_corners,
        label_=f1_priest_37_label,
        doors=f1_priest_37_doors),
    room_data(name="f1_bath_6",
        corners=f1_bath_6_corners,
        label_=f1_bath_6_label,
        doors=f1_bath_6_doors),
    room_data(name="f1_hallway_41",
        corners=f1_hallway_41_corners,
        label_=f1_hallway_41_label,
        doors=f1_hallway_41_doors),
    room_data(name="f1_great_chamber_8",
        corners=f1_great_chamber_8_corners,
        label_=f1_great_chamber_8_label,
        doors=f1_great_chamber_8_doors),
    room_data(name="f1_closet_8a",
        corners=f1_closet_8a_corners,
        doors=f1_closet_8a_doors),
    room_data(name="f1_closet_9a",
        corners=f1_closet_9a_corners,
        doors=f1_closet_9a_doors),
    room_data(name="f1_waiting_room_3",
        corners=f1_waiting_room_3_corners,
        label_=f1_waiting_room_3_label,
        doors=f1_waiting_room_3_doors),
    room_data(name="f1_hall_9",
        corners=f1_hall_9_corners,
        label_=f1_hall_9_label,
        doors=f1_hall_9_doors),
    room_data(name="f1_foyer_2",
        corners=f1_foyer_2_corners,
        label_=f1_foyer_2_label,
        doors=f1_foyer_2_doors),
    room_data(name="f1_coat_closet_2a",
        corners=f1_coat_closet_2a_corners,
        doors=f1_coat_closet_2a_doors),
    room_data(name="f1_vest_4",
        corners=f1_vest_4_corners,
        label_=f1_vest_4_label,
        doors=f1_vest_4_doors),
    room_data(name="f1_trophy_6",
        corners=f1_trophy_6_corners,
        label_=f1_trophy_6_label,
        doors=f1_trophy_6_doors),
    room_data(name="f1_serving_pantry_10",
        corners=f1_serving_pantry_10_corners,
        label_=f1_serving_pantry_10_label,
        doors=f1_serving_pantry_10_doors),
    room_data(name="f1_stair_hall_42",
        corners=f1_stair_hall_42_corners,
        doors=f1_stair_hall_42_doors),
    room_data(name="f1_closet_10a",
        corners=f1_closet_10a_corners,
        doors=f1_closet_10a_doors),
    room_data(name="f1_great_hall_11",
        corners=f1_great_hall_11_corners,
        label_=f1_great_hall_11_label,
        doors=f1_great_hall_11_doors),
    room_data(name="f1_stage_12",
        corners=f1_stage_12_corners,
        label_=f1_stage_12_label,
        doors=f1_stage_12_doors),
    room_data(name="f1_noble_parlor_32",
        corners=f1_noble_parlor_32_corners,
        label_=f1_noble_parlor_32_label,
        doors=f1_noble_parlor_32_doors),
    room_data(name="f1_guest_a_33",
        corners=f1_guest_a_33_corners,
        label_=f1_guest_a_33_label,
        doors=f1_guest_a_33_doors),
    room_data(name="f1_guest_b_34",
        corners=f1_guest_b_34_corners,
        label_=f1_guest_b_34_label,
        doors=f1_guest_b_34_doors),
    room_data(name="f1_guest_c_35",
        corners=f1_guest_c_35_corners,
        label_=f1_guest_c_35_label,
        doors=f1_guest_c_35_doors),
    room_data(name="f1_guest_d_36",
        corners=f1_guest_d_36_corners,
        label_=f1_guest_d_36_label,
        doors=f1_guest_d_36_doors),
    room_data(name="f1_great_kitchen_43",
        corners=f1_great_kitchen_43_corners,
        label_=f1_great_kitchen_43_label,
        doors=f1_great_kitchen_43_doors),
    room_data(name="f1_prep_44",
        corners=f1_prep_44_corners,
        label_=f1_prep_44_label,
        doors=f1_prep_44_doors),
    room_data(name="f1_wash_up_45",
        corners=f1_wash_up_45_corners,
        label_=f1_wash_up_45_label,
        doors=f1_wash_up_45_doors),
    room_data(name="f1_serv_46",
        corners=f1_serv_46_corners,
        label_=f1_serv_46_label,
        doors=f1_serv_46_doors),
    room_data(name="f1_service_hall_49",
        corners=f1_service_hall_49_corners,
        label_=f1_service_hall_49_label,
        doors=f1_service_hall_49_doors),
    room_data(name="f1_servants_hall_47",
        corners=f1_servants_hall_47_corners,
        label_=f1_servants_hall_47_label,
        doors=f1_servants_hall_47_doors),
    room_data(name="f1_men_s_quarters_48",
        corners=f1_men_s_quarters_48_corners,
        label_=f1_men_s_quarters_48_label,
        doors=f1_men_s_quarters_48_doors),
    room_data(name="f1_ne_tower_ground_level_5a",
        corners=f1_ne_tower_ground_level_5a_corners,
        label_=f1_ne_tower_ground_level_5a_label,
        doors=f1_ne_tower_ground_level_5a_doors,
        holes=f1_ne_tower_ground_level_5a_holes),
    room_data(name="f1_tower_38b",
        corners=f1_tower_38b_corners,
        label_=f1_tower_38b_label,
        holes=f1_tower_38b_holes),
    room_data(name="f1_tower_39b",
        corners=f1_tower_39b_corners,
        label_=f1_tower_39b_label,
        holes=f1_tower_39b_holes),
    room_data(name="f1_tower_40b",
        corners=f1_tower_40b_corners,
        label_=f1_tower_40b_label,
        holes=f1_tower_40b_holes)
];

f1_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [f1_hall_9_corners[1], -90, false, 0.5],   // f1_hall_9
    [f1_serving_pantry_10_corners[0] + [-1,-1], 90, false, 0.5],   // f1_serving_pantry_10
    [f1_great_hall_11_corners[2] + [1.9,0], 0, false, 1],   // f1_great_hall_11
    [f1_priest_37_corners[3] + [0,-1], -90, false, 0.5],   // f1_priest_37
    [f1_noble_parlor_32_corners[2] + [2.5,0], 0, false, 1],   // f1_noble_parlor_32
    [f1_guest_d_36_corners[1] + [0,-1], -90, false, 0.5],   // f1_guest_d_36
    [f1_great_kitchen_43_corners[0] + [0,-4], -90, false, 0.5],   // f1_great_kitchen_43
    [f1_great_kitchen_43_corners[2] + [-1,4], 90, false, 0.5],   // f1_great_kitchen_43
    [f1_servants_hall_47_corners[0] + [-1,-3], 90, false, 0.5],   // f1_servants_hall_47
    [f1_bath_6_corners[0] + [-1,-2], 90, false, 0.5],   // f1_bath_6
    [f1_guest_a_33_corners[3] + [-1,0], 90, false, 0.5],   // f1_guest_a_33
    [f1_guest_b_34_corners[0] + [-1,-1], 90, false, 0.5],   // f1_guest_b_34
    [f1_great_chamber_8_corners[0] + [0,3], -90, false, 0.5],   // f1_great_chamber_8
    [f1_foyer_2_corners[1] + [0,1], -90, false, 0.5],   // f1_foyer_2
    [f1_trophy_6_corners[1] + [0,-1], -90, false, 0.5],   // f1_trophy_6
    [f1_stage_12_corners[1] + [1,-1], 180, false, 0.5],   // f1_stage_12
    [f1_vest_4_corners[3], 90, false, 0.5],   // f1_vest_4
    [f1_men_s_quarters_48_corners[3] + [0,-1], -90, false, 0.5],   // f1_men_s_quarters_48
    [f1_men_s_quarters_48_corners[2] + [-1,-2], 90, false, 0.5],   // f1_men_s_quarters_48
    [f1_waiting_room_3_corners[1] + [-1,0], 90, false, 0.5],   // f1_waiting_room_3
    [f1_guest_c_35_corners[0] + [-1,-1], 90, false, 0.5],   // f1_guest_c_35
    [f1_prep_44_corners[1] + [0,2], -90, false, 0.5],   // f1_prep_44
    [f1_chapel_7_corners[1] + [-1,1], 90, false, 0.5],   // f1_chapel_7
    [f1_great_kitchen_43_corners[2] + [-1,4], -90, true, 0.5],   // f1_great_kitchen_43
    [f1_bath_6_corners[3] + [-1,2], 180, true, 0.5],   // f1_bath_6
    [f1_stair_hall_42_corners[2] + [-1,0], 90, true, 0.5],   // f1_stair_hall_42
    [f1_bath_6_corners[0] + [-1,-1], 0, true, 0.5]   // f1_bath_6
];
f1_stairs = [   // [cells in climbing order, single-cell heading]
    [[f1_stair_hall_42_corners[1] + [1,0], f1_stair_hall_42_corners[1] + [1,1], f1_stair_hall_42_corners[1] + [0,1]], [0,1]],
    [[f1_foyer_2_corners[0] + [1,-1]], [1,0]],
    [[f1_service_hall_49_corners[0] + [-1,0], f1_service_hall_49_corners[0] + [-1,1]], [0,1]]
];
f1_garderobes = [f1_priest_37_corners[2] + [0,-1], f1_servants_hall_47_corners[2] + [2.5,0], f1_men_s_quarters_48_corners[1] + [-2.5,0]];
f1_wall_rings = [];   // walls around solid cores that no room occupies

// =====================================================================
// Second floor
// =====================================================================
f2_hall_13_corners = concat([f1_hallway_41_corners[3]], path(f1_hallway_41_corners[2], [[-1,0]]), path(f1_hallway_41_corners[7], [[1,0]]), [f1_hallway_41_corners[0], f1_foyer_2_corners[1], f1_foyer_2_corners[2]], path(f1_foyer_2_corners[3], [[1,0], [0,5]]));
f2_hall_13_label = ["13", f2_hall_13_corners[3] + [0.08,-0.98]];
f2_hall_13_doors = [[f2_hall_13_corners[0] + [0,-1.75], 0.5, false],
    [f2_hall_13_corners[1] + [0,0.25], 0.5, false],
    [f2_hall_13_corners[0] + [1.75,0], 0.5],
    [f2_hall_13_corners[10] + [0,-0.75], 0.5, false],
    [f2_hall_13_corners[9] + [0,1.25], 0.5, false],
    [f2_hall_13_corners[9] + [-0.45,0], 0.43],
    [f2_hall_13_corners[3] + [0.5,0], 0.4]];
f2_hall_13_holes = [path(f2_hall_13_corners[1] + [1,0], [[2,0], [0,3], [-2,0]]),
    path(f2_hall_13_corners[6], [[2,0], [0,3], [-2,0]])];

f2_guest_bed_14_corners = concat([f2_hall_13_corners[3], f2_hall_13_corners[2]], path(f2_hall_13_corners[1], [[0,2], [-4,0], [0,-3]]));
f2_guest_bed_14_label = ["14", f2_guest_bed_14_corners[1] + [-1.92,0.02]];
f2_guest_bed_14_doors = [f2_hall_13_doors[1]];

f2_morning_room_15_corners = concat([f2_guest_bed_14_corners[4]], path(f2_guest_bed_14_corners[3], [[0,6], [-4,0]]));
f2_morning_room_15_label = ["15", f2_morning_room_15_corners[0] + [1.08,2.02]];
f2_morning_room_15_doors = [f2_hall_13_doors[0]];

f2_master_bedroom_16_corners = concat([f2_hall_13_corners[0]], path(f2_hall_13_corners[10], [[0,4], [-4,0]]));
f2_master_bedroom_16_label = ["16", f2_master_bedroom_16_corners[0] + [1.08,1.02]];
f2_master_bedroom_16_doors = [f2_hall_13_doors[2],
    [f2_master_bedroom_16_corners[2] + [0,-1.75], 0.5, false]];

f2_guardroom_68_corners = concat(path(f2_hall_13_corners[5], [[-3,0], [0,-2]]), [f2_hall_13_corners[6]]);
f2_guardroom_68_label = ["68", f2_guardroom_68_corners[0] + [-1.5,-1]];
f2_guardroom_68_doors = [f2_hall_13_doors[6]];

f2_guest_bed_14_2_corners = concat([f2_hall_13_corners[8]], path(f2_hall_13_corners[7], [[5,0], [0,3]]));
f2_guest_bed_14_2_label = ["14", f2_guest_bed_14_2_corners[1] + [1.08,1.02]];
f2_guest_bed_14_2_doors = [f2_hall_13_doors[5]];

f2_office_records_18_corners = concat([f2_hall_13_corners[9]], path(f2_guest_bed_14_2_corners[3], [[0,4], [-4,0]]));
f2_office_records_18_label = ["18", f2_office_records_18_corners[0] + [1.08,1.02]];
f2_office_records_18_doors = [f2_hall_13_doors[4]];

f2_bath_17_corners = concat([f2_office_records_18_corners[3]], path(f2_office_records_18_corners[2], [[0,2], [-4,0]]));
f2_bath_17_label = ["17", f2_bath_17_corners[0] + [1.08,0.02]];
f2_bath_17_doors = [f2_hall_13_doors[3],
    [f2_bath_17_corners[3] + [1.75,0], 0.5]];

f2_service_landing_55_corners = concat([f2_master_bedroom_16_corners[2], f2_bath_17_corners[3]], path(f2_bath_17_corners[2], [[0,3]]));
f2_service_landing_55_label = ["55", f2_service_landing_55_corners[1] + [1.08,1.02]];
f2_service_landing_55_doors = [f2_master_bedroom_16_doors[1],
    f2_bath_17_doors[1],
    [f2_service_landing_55_corners[3] + [0,-0.75], 0.5, false]];

f2_ne_tower_upper_levels_5b_corners = path(f2_guardroom_68_corners[1], [[-4,0], [0,-4], [4,0]]);
f2_ne_tower_upper_levels_5b_label = ["5b", f2_ne_tower_upper_levels_5b_corners[1] + [1.08,-0.98]];
f2_ne_tower_upper_levels_5b_holes = [path(f2_ne_tower_upper_levels_5b_corners[2] + [1,1], [[2,0], [0,2], [-2,0]])];

f2_service_gallery_56_corners = path(f2_service_landing_55_corners[3], [[0,-1], [8,0], [0,1]]);
f2_service_gallery_56_label = ["56", f2_service_gallery_56_corners[1] + [3.08,0.02]];
f2_service_gallery_56_doors = [f2_service_landing_55_doors[2],
    [f2_service_gallery_56_corners[2] + [0,0.25], 0.5, false]];

f2_women_s_dormitory_50_corners = path(f2_service_gallery_56_corners[3], [[0,-3], [-1,0], [0,-1], [1,0], [0,-5], [4,0], [0,9]]);
f2_women_s_dormitory_50_label = ["50", f2_women_s_dormitory_50_corners[4] + [1.08,-0.98]];
f2_women_s_dormitory_50_doors = [f2_service_gallery_56_doors[1],
    [f2_women_s_dormitory_50_corners[5] + [1.75,0], 0.5]];

f2_service_hall_51_corners = path(f2_women_s_dormitory_50_corners[5], [[0,-1], [6,0], [0,2], [-1,0], [0,-1]]);
f2_service_hall_51_label = ["51", f2_service_hall_51_corners[1] + [1.58,0.02]];
f2_service_hall_51_doors = [f2_women_s_dormitory_50_doors[1],
    [f2_service_hall_51_corners[1] + [1.25,0], 0.5],
    [f2_service_hall_51_corners[2] + [-1.75,0], 0.5]];

f2_tower_39b_corners = path(f2_women_s_dormitory_50_corners[7], [[0,-4], [4,0], [0,4]]);
f2_tower_39b_label = ["39b", f2_tower_39b_corners[0] + [1.08,-0.98]];
f2_tower_39b_holes = [path(f2_tower_39b_corners[1] + [1,1], [[2,0], [0,2], [-2,0]])];

f2_housekeeper_52_corners = path(f2_service_hall_51_corners[1], [[0,-3], [3,0], [0,3]]);
f2_housekeeper_52_label = ["52", f2_housekeeper_52_corners[1] + [0.58,1.02]];
f2_housekeeper_52_doors = [f2_service_hall_51_doors[1],
    [f2_housekeeper_52_corners[1] + [1.25,0], 0.5]];

f2_steward_53_corners = concat([f2_service_hall_51_corners[2], f2_housekeeper_52_corners[3]], path(f2_housekeeper_52_corners[2], [[3,0]]));
f2_steward_53_label = ["53", f2_steward_53_corners[2] + [1.08,1.02]];
f2_steward_53_doors = [f2_service_hall_51_doors[2]];

f2_linen_laundry_stores_54_corners = concat([f2_steward_53_corners[3]], path(f2_housekeeper_52_corners[1], [[0,-3], [6,0]]));
f2_linen_laundry_stores_54_label = ["54", f2_linen_laundry_stores_54_corners[2] + [2.08,1.02]];
f2_linen_laundry_stores_54_doors = [f2_housekeeper_52_doors[1]];

f2_tower_40b_corners = path(f2_linen_laundry_stores_54_corners[3], [[4,0], [0,4], [-4,0]]);
f2_tower_40b_label = ["40b", f2_tower_40b_corners[3] + [1.08,-0.98]];
f2_tower_40b_holes = [path(f2_tower_40b_corners[0] + [1,1], [[2,0], [0,2], [-2,0]])];

f2_guest_14_corners = path(f2_hall_13_corners[8], [[0,3], [-2,0], [0,-3]]);
f2_guest_14_label = ["14", f2_guest_14_corners[3] + [0.08,1.02]];
f2_guest_14_doors = [[f2_guest_14_corners[3] + [0,0.25], 0.5, false],
    [f2_guest_14_corners[1] + [0,-0.75], 0.5, false]];

f2_tower_38b_corners = path(f2_morning_room_15_corners[3], [[0,4], [-4,0], [0,-4]]);
f2_tower_38b_label = ["38b", f2_tower_38b_corners[2] + [1.08,-0.98]];
f2_tower_38b_holes = [path(f2_tower_38b_corners[3] + [1,1], [[2,0], [0,2], [-2,0]])];

second_floor = [
    room_data(name="f2_morning_room_15",
        corners=f2_morning_room_15_corners,
        label_=f2_morning_room_15_label,
        doors=f2_morning_room_15_doors),
    room_data(name="f2_guest_bed_14",
        corners=f2_guest_bed_14_corners,
        label_=f2_guest_bed_14_label,
        doors=f2_guest_bed_14_doors),
    room_data(name="f2_master_bedroom_16",
        corners=f2_master_bedroom_16_corners,
        label_=f2_master_bedroom_16_label,
        doors=f2_master_bedroom_16_doors),
    room_data(name="f2_bath_17",
        corners=f2_bath_17_corners,
        label_=f2_bath_17_label,
        doors=f2_bath_17_doors),
    room_data(name="f2_service_landing_55",
        corners=f2_service_landing_55_corners,
        label_=f2_service_landing_55_label,
        doors=f2_service_landing_55_doors),
    room_data(name="f2_service_gallery_56",
        corners=f2_service_gallery_56_corners,
        label_=f2_service_gallery_56_label,
        doors=f2_service_gallery_56_doors),
    room_data(name="f2_office_records_18",
        corners=f2_office_records_18_corners,
        label_=f2_office_records_18_label,
        doors=f2_office_records_18_doors),
    room_data(name="f2_guest_14",
        corners=f2_guest_14_corners,
        label_=f2_guest_14_label,
        doors=f2_guest_14_doors),
    room_data(name="f2_guest_bed_14_2",
        corners=f2_guest_bed_14_2_corners,
        label_=f2_guest_bed_14_2_label,
        doors=f2_guest_bed_14_2_doors),
    room_data(name="f2_hall_13",
        corners=f2_hall_13_corners,
        label_=f2_hall_13_label,
        doors=f2_hall_13_doors,
        holes=f2_hall_13_holes),
    room_data(name="f2_women_s_dormitory_50",
        corners=f2_women_s_dormitory_50_corners,
        label_=f2_women_s_dormitory_50_label,
        doors=f2_women_s_dormitory_50_doors),
    room_data(name="f2_service_hall_51",
        corners=f2_service_hall_51_corners,
        label_=f2_service_hall_51_label,
        doors=f2_service_hall_51_doors),
    room_data(name="f2_housekeeper_52",
        corners=f2_housekeeper_52_corners,
        label_=f2_housekeeper_52_label,
        doors=f2_housekeeper_52_doors),
    room_data(name="f2_steward_53",
        corners=f2_steward_53_corners,
        label_=f2_steward_53_label,
        doors=f2_steward_53_doors),
    room_data(name="f2_linen_laundry_stores_54",
        corners=f2_linen_laundry_stores_54_corners,
        label_=f2_linen_laundry_stores_54_label,
        doors=f2_linen_laundry_stores_54_doors),
    room_data(name="f2_ne_tower_upper_levels_5b",
        corners=f2_ne_tower_upper_levels_5b_corners,
        label_=f2_ne_tower_upper_levels_5b_label,
        holes=f2_ne_tower_upper_levels_5b_holes),
    room_data(name="f2_tower_38b",
        corners=f2_tower_38b_corners,
        label_=f2_tower_38b_label,
        holes=f2_tower_38b_holes),
    room_data(name="f2_tower_39b",
        corners=f2_tower_39b_corners,
        label_=f2_tower_39b_label,
        holes=f2_tower_39b_holes),
    room_data(name="f2_tower_40b",
        corners=f2_tower_40b_corners,
        label_=f2_tower_40b_label,
        holes=f2_tower_40b_holes),
    room_data(name="f2_guardroom_68",
        corners=f2_guardroom_68_corners,
        label_=f2_guardroom_68_label,
        doors=f2_guardroom_68_doors)
];

f2_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [f2_guest_14_corners[0] + [-1,0], 90, false, 0.5],   // f2_guest_14
    [f2_bath_17_corners[1] + [-1,1], 90, false, 0.5],   // f2_bath_17
    [f2_guest_bed_14_2_corners[3] + [-2,-1], 180, false, 0.5],   // f2_guest_bed_14_2
    [f2_women_s_dormitory_50_corners[3], -90, false, 0.5],   // f2_women_s_dormitory_50
    [f2_morning_room_15_corners[0] + [2,0], 0, false, 0.5],   // f2_morning_room_15
    [f2_master_bedroom_16_corners[0] + [0,1], -90, false, 0.5],   // f2_master_bedroom_16
    [f2_office_records_18_corners[0] + [2,0], 0, false, 0.5],   // f2_office_records_18
    [f2_guardroom_68_corners[0] + [-1,-1], 90, false, 0.5],   // f2_guardroom_68
    [f2_housekeeper_52_corners[0] + [0,-1], -90, false, 0.5],   // f2_housekeeper_52
    [f2_steward_53_corners[3] + [-1,1], 90, false, 0.5],   // f2_steward_53
    [f2_guest_bed_14_2_corners[0] + [0,-1], -90, true, 0.5],   // f2_guest_bed_14_2
    [f2_guest_bed_14_corners[1] + [-1,1], 180, false, 0.5],   // f2_guest_bed_14
    [f2_service_landing_55_corners[2] + [-1,0], 90, true, 0.5],   // f2_service_landing_55
    [f2_morning_room_15_corners[0] + [2,0], 180, true, 0.5],   // f2_morning_room_15
    [f2_morning_room_15_corners[0] + [2,1], 0, true, 0.5]   // f2_morning_room_15
];
f2_stairs = [   // [cells in climbing order, single-cell heading]
    [[f2_hall_13_corners[5], f2_hall_13_corners[5] + [1,0]], [0,1]],
    [[f2_service_hall_51_corners[5], f2_service_hall_51_corners[5] + [0,-1]], [0,1]],
    [[f2_hall_13_corners[0] + [1,-2], f2_hall_13_corners[0] + [2,-2]], [0,1]]
];
f2_garderobes = [f2_master_bedroom_16_corners[2] + [-1,-0.6], f2_morning_room_15_corners[0] + [0.1,0.5], f2_women_s_dormitory_50_corners[6] + [-1,0.5], f2_guest_bed_14_2_corners[2] + [-2,0]];
f2_wall_rings = [];   // walls around solid cores that no room occupies
f2_railings = [   // [from, to]: a wall that is only a railing (open above railing height in 3D, no wall on the flat plan)
    [f2_service_gallery_56_corners[1], f2_service_gallery_56_corners[2]]   // service gallery 56, over the great kitchen
];

// =====================================================================
// Third floor
// =====================================================================
f3_ne_tower_upper_levels_5b_corners = f1_ne_tower_ground_level_5a_corners;
f3_ne_tower_upper_levels_5b_label = ["5b", f3_ne_tower_upper_levels_5b_corners[1] + [1.08,-0.98]];
f3_ne_tower_upper_levels_5b_holes = [path(f3_ne_tower_upper_levels_5b_corners[2] + [1,1], [[2,0], [0,2], [-2,0]])];

f3_tower_38b_corners = f1_tower_38b_corners;
f3_tower_38b_label = ["38b", f3_tower_38b_corners[2] + [1.08,-0.98]];
f3_tower_38b_holes = [path(f3_tower_38b_corners[3] + [1,1], [[2,0], [0,2], [-2,0]])];

f3_tower_39b_corners = f1_tower_39b_corners;
f3_tower_39b_label = ["39b", f3_tower_39b_corners[0] + [1.08,-0.98]];
f3_tower_39b_holes = [path(f3_tower_39b_corners[1] + [1,1], [[2,0], [0,2], [-2,0]])];

f3_tower_40b_corners = f1_tower_40b_corners;
f3_tower_40b_label = ["40b", f3_tower_40b_corners[3] + [1.08,-0.98]];
f3_tower_40b_holes = [path(f3_tower_40b_corners[0] + [1,1], [[2,0], [0,2], [-2,0]])];

f3_victro_21_corners = concat(path(f1_waiting_room_3_corners[3], [[-2,0], [0,-3]]), [f2_hall_13_corners[1]]);
f3_victro_21_label = ["21", f3_victro_21_corners[2] + [0.08,0.02]];
f3_victro_21_doors = [[f3_victro_21_corners[3] + [0,0.25], 0.5, false]];

f3_lady_s_maid_21_corners = concat([f3_victro_21_corners[1]], path(f3_victro_21_corners[0], [[0,3], [-2,0]]));
f3_lady_s_maid_21_label = ["21", f3_lady_s_maid_21_corners[0] + [0.08,1.02]];
f3_lady_s_maid_21_doors = [[f3_lady_s_maid_21_corners[1] + [0,0.25], 0.5, false]];

f3_hall_20_corners = concat(path(f2_hall_13_corners[4], [[2,0], [0,1]]), path(f2_hall_13_corners[9], [[0,1], [-3,0], [0,3], [-1,0]]));
f3_hall_20_label = ["20", f3_hall_20_corners[0] + [0.08,0.02]];
f3_hall_20_doors = [f3_lady_s_maid_21_doors[0],
    f3_victro_21_doors[0],
    [f3_hall_20_corners[6] + [0,-0.75], 0.5, false],
    [f3_hall_20_corners[3] + [0,0.25], 0.5, false],
    [f3_hall_20_corners[1] + [0,0.25], 0.5, false],
    [f3_hall_20_corners[5] + [0.25,0], 0.5],
    [f3_hall_20_corners[4] + [-0.75,0], 0.5]];

f3_nursery_24_corners = concat([f3_hall_20_corners[7]], path(f3_hall_20_corners[6], [[0,-1], [3,0], [0,4], [-4,0]]));
f3_nursery_24_label = ["24", f3_nursery_24_corners[1] + [0.08,1.02]];
f3_nursery_24_doors = [f3_hall_20_doors[2],
    [f3_nursery_24_corners[4] + [0,-1.75], 0.5, false]];

f3_children_23_corners = concat([f3_nursery_24_corners[4]], path(f3_hall_20_corners[3], [[2,0], [0,3], [2,0], [0,4]]));
f3_children_23_label = ["23", f3_children_23_corners[3] + [-1.42,1.02]];
f3_children_23_doors = [f3_nursery_24_doors[1],
    f3_hall_20_doors[3],
    [f3_children_23_corners[3] + [0,-0.75], 0.5, false]];

f3_agatha_23a_corners = concat([f3_children_23_corners[4], f3_children_23_corners[3]], path(f3_children_23_corners[2], [[2,0]]));
f3_agatha_23a_doors = [f3_children_23_doors[2]];

f3_room_corners = concat([f3_nursery_24_corners[2]], path(f3_hall_20_corners[5], [[1,0], [0,1], [1,0], [0,1]]));
f3_room_doors = [f3_hall_20_doors[5]];

f3_room_2_corners = [f3_hall_20_corners[4], f3_nursery_24_corners[3], f3_room_corners[5], f3_room_corners[4], f3_room_corners[3], f3_room_corners[2]];
f3_room_2_doors = [f3_hall_20_doors[6]];

f3_family_room_22_corners = path(f3_hall_20_corners[2], [[0,-2], [1,0], [0,-1], [3,0], [0,1], [1,0], [0,2]]);
f3_family_room_22_label = ["22", f3_family_room_22_corners[2] + [0.08,0.02]];
f3_family_room_22_doors = [f3_hall_20_doors[4]];

third_floor = [
    room_data(name="f3_lady_s_maid_21",
        corners=f3_lady_s_maid_21_corners,
        label_=f3_lady_s_maid_21_label,
        doors=f3_lady_s_maid_21_doors),
    room_data(name="f3_victro_21",
        corners=f3_victro_21_corners,
        label_=f3_victro_21_label,
        doors=f3_victro_21_doors),
    room_data(name="f3_nursery_24",
        corners=f3_nursery_24_corners,
        label_=f3_nursery_24_label,
        doors=f3_nursery_24_doors),
    room_data(name="f3_children_23",
        corners=f3_children_23_corners,
        label_=f3_children_23_label,
        doors=f3_children_23_doors),
    room_data(name="f3_hall_20",
        corners=f3_hall_20_corners,
        label_=f3_hall_20_label,
        doors=f3_hall_20_doors),
    room_data(name="f3_room",
        corners=f3_room_corners,
        doors=f3_room_doors),
    room_data(name="f3_room_2",
        corners=f3_room_2_corners,
        doors=f3_room_2_doors),
    room_data(name="f3_family_room_22",
        corners=f3_family_room_22_corners,
        label_=f3_family_room_22_label,
        doors=f3_family_room_22_doors),
    room_data(name="f3_agatha_23a",
        corners=f3_agatha_23a_corners,
        doors=f3_agatha_23a_doors),
    room_data(name="f3_ne_tower_upper_levels_5b",
        corners=f3_ne_tower_upper_levels_5b_corners,
        label_=f3_ne_tower_upper_levels_5b_label,
        holes=f3_ne_tower_upper_levels_5b_holes),
    room_data(name="f3_tower_38b",
        corners=f3_tower_38b_corners,
        label_=f3_tower_38b_label,
        holes=f3_tower_38b_holes),
    room_data(name="f3_tower_39b",
        corners=f3_tower_39b_corners,
        label_=f3_tower_39b_label,
        holes=f3_tower_39b_holes),
    room_data(name="f3_tower_40b",
        corners=f3_tower_40b_corners,
        label_=f3_tower_40b_label,
        holes=f3_tower_40b_holes)
];

f3_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [f3_children_23_corners[5] + [-1,-1], 90, false, 0.5],   // f3_children_23
    [f3_victro_21_corners[1] + [0,-1], 180, false, 0.5],   // f3_victro_21
    [f3_agatha_23a_corners[2], 0, false, 0.5],   // f3_agatha_23a
    [f3_family_room_22_corners[5] + [0,1], 180, false, 0.5],   // f3_family_room_22
    [f3_nursery_24_corners[5] + [0,-1], -90, false, 0.5],   // f3_nursery_24
    [f3_family_room_22_corners[0] + [0.5,-1], 180, true, 0.5],   // f3_family_room_22
    [f3_lady_s_maid_21_corners[0], 0, false, 0.5]   // f3_lady_s_maid_21
];
f3_stairs = [   // [cells in climbing order, single-cell heading]
    [[f3_room_corners[1], f3_room_corners[1] + [1,0], f3_room_corners[1] + [2,0], f3_room_corners[1] + [2,1], f3_room_corners[1] + [1,1], f3_room_corners[1] + [0,1]], [0,1]]
];
f3_garderobes = [f3_nursery_24_corners[5] + [0.6,-0.6], f3_children_23_corners[0] + [0.2,-0.6], f3_lady_s_maid_21_corners[3] + [0.1,-0.6]];
f3_wall_rings = [];   // walls around solid cores that no room occupies

// =====================================================================
// Roofs
// =====================================================================
rf_flat_roof_62_corners = concat([f2_morning_room_15_corners[3], f1_bath_6_corners[2], f2_guardroom_68_corners[1], f2_guardroom_68_corners[2], f2_hall_13_corners[7], f3_family_room_22_corners[2], f3_family_room_22_corners[1], f3_hall_20_corners[1], f2_hall_13_corners[4], f2_guest_bed_14_corners[2], f3_victro_21_corners[2], f3_lady_s_maid_21_corners[3], f3_lady_s_maid_21_corners[2]], path(f3_nursery_24_corners[5], [[7,0], [0,-1]]), [f2_service_landing_55_corners[2], f2_service_landing_55_corners[3], f1_great_chamber_8_corners[5], f2_morning_room_15_corners[2]]);
rf_flat_roof_62_label = ["62", rf_flat_roof_62_corners[14] + [-1.92,0.02]];
rf_flat_roof_62_doors = [[rf_flat_roof_62_corners[3] + [0,0.75], 0.5, false]];

rf_main_roof_corners = concat([rf_flat_roof_62_corners[12], rf_flat_roof_62_corners[11], rf_flat_roof_62_corners[10], rf_flat_roof_62_corners[9], rf_flat_roof_62_corners[8], rf_flat_roof_62_corners[7], rf_flat_roof_62_corners[6], rf_flat_roof_62_corners[5]], path(rf_flat_roof_62_corners[4], [[3,0], [0,1], [1,0], [0,2], [1,0]]), [rf_flat_roof_62_corners[16], rf_flat_roof_62_corners[15], rf_flat_roof_62_corners[14], rf_flat_roof_62_corners[13]]);

rf_room_corners = concat([rf_main_roof_corners[13], rf_main_roof_corners[12], rf_main_roof_corners[11], rf_main_roof_corners[10]], path(rf_main_roof_corners[9], [[2,0]]));

rf_noble_wing_roof_63_corners = concat(path(rf_flat_roof_62_corners[0], [[-9,0], [0,-6], [3,0], [0,-3]]), [rf_flat_roof_62_corners[1]]);
rf_noble_wing_roof_63_label = ["63", rf_noble_wing_roof_63_corners[3] + [1.08,2.02]];
rf_noble_wing_roof_63_doors = [[rf_noble_wing_roof_63_corners[5] + [-1.25,0], 0.5]];

rf_tower_26_corners = path(rf_flat_roof_62_corners[2], [[-4,0], [0,-4], [4,0]]);
rf_tower_26_label = ["26", rf_tower_26_corners[1] + [1.08,-0.98]];
rf_tower_26_doors = [rf_flat_roof_62_doors[0],
    rf_noble_wing_roof_63_doors[0]];
rf_tower_26_holes = [path(rf_tower_26_corners[2] + [1,1], [[2,0], [0,2], [-2,0]])];

rf_tower_38c_corners = path(rf_noble_wing_roof_63_corners[0], [[0,4], [-4,0], [0,-4]]);
rf_tower_38c_label = ["38c", rf_tower_38c_corners[2] + [1.08,-0.98]];
rf_tower_38c_doors = [[rf_tower_38c_corners[0] + [0,1.25], 0.5, false]];
rf_tower_38c_holes = [path(rf_tower_38c_corners[3] + [1,1], [[2,0], [0,2], [-2,0]])];

rf_priest_roof_corners = path(rf_flat_roof_62_corners[0], [[3,0], [0,3], [-3,0]]);
rf_priest_roof_doors = [rf_tower_38c_doors[0]];

rf_wall_walk_65_corners = path(rf_flat_roof_62_corners[17], [[0,-1], [8,0], [0,1]]);
rf_wall_walk_65_label = ["65", rf_wall_walk_65_corners[2] + [-3.92,0.02]];

rf_kitchen_roof_corners = concat([rf_wall_walk_65_corners[2]], path(rf_wall_walk_65_corners[1], [[0,-7], [8,0]]));

rf_west_wing_roof_64_corners = path(rf_wall_walk_65_corners[3], [[0,-16], [6,0], [0,8], [-1,0], [0,-1], [-1,0], [0,9]]);
rf_west_wing_roof_64_label = ["64", rf_west_wing_roof_64_corners[4] + [-3.92,2.02]];
rf_west_wing_roof_64_doors = [[rf_west_wing_roof_64_corners[7] + [0,-2.25], 0.5, false],
    [rf_west_wing_roof_64_corners[2] + [0,1.75], 0.5, false]];

rf_servants_hall_roof_corners = path(rf_west_wing_roof_64_corners[1], [[0,7], [-6,0], [0,-7]]);

rf_valley_walk_66_corners = concat(path(rf_kitchen_roof_corners[3], [[-6,0]]), [rf_servants_hall_roof_corners[2], rf_servants_hall_roof_corners[1]]);
rf_valley_walk_66_label = ["66", rf_valley_walk_66_corners[2] + [2.08,0.02]];

rf_serving_roof_corners = concat([rf_valley_walk_66_corners[1]], path(rf_kitchen_roof_corners[2], [[0,-2], [2,0]]));

rf_tower_39c_corners = path(rf_west_wing_roof_64_corners[7], [[0,-4], [4,0], [0,4]]);
rf_tower_39c_label = ["39c", rf_tower_39c_corners[0] + [1.08,-0.98]];
rf_tower_39c_doors = [rf_west_wing_roof_64_doors[0]];
rf_tower_39c_holes = [path(rf_tower_39c_corners[1] + [1,1], [[2,0], [0,2], [-2,0]])];

rf_tower_40c_corners = path(rf_west_wing_roof_64_corners[2], [[4,0], [0,4], [-4,0]]);
rf_tower_40c_label = ["40c", rf_tower_40c_corners[3] + [1.08,-0.98]];
rf_tower_40c_doors = [rf_west_wing_roof_64_doors[1]];
rf_tower_40c_holes = [path(rf_tower_40c_corners[0] + [1,1], [[2,0], [0,2], [-2,0]])];

rf_widow_s_walk_25_corners = concat([f1_hall_9_corners[5]], path(f1_hall_9_corners[0], [[0,-7], [2,0]]));
rf_widow_s_walk_25_label = ["25", rf_widow_s_walk_25_corners[2] + [0.08,1.02]];
rf_widow_s_walk_25_doors = [[rf_widow_s_walk_25_corners[0] + [-0.75,0], 0.5]];

roofs = [
    room_data(name="rf_main_roof",
        corners=rf_main_roof_corners),
    room_data(name="rf_flat_roof_62",
        corners=rf_flat_roof_62_corners,
        label_=rf_flat_roof_62_label,
        doors=rf_flat_roof_62_doors),
    room_data(name="rf_room",
        corners=rf_room_corners),
    room_data(name="rf_widow_s_walk_25",
        corners=rf_widow_s_walk_25_corners,
        label_=rf_widow_s_walk_25_label,
        doors=rf_widow_s_walk_25_doors),
    room_data(name="rf_noble_wing_roof_63",
        corners=rf_noble_wing_roof_63_corners,
        label_=rf_noble_wing_roof_63_label,
        doors=rf_noble_wing_roof_63_doors),
    room_data(name="rf_priest_roof",
        corners=rf_priest_roof_corners,
        doors=rf_priest_roof_doors),
    room_data(name="rf_kitchen_roof",
        corners=rf_kitchen_roof_corners),
    room_data(name="rf_servants_hall_roof",
        corners=rf_servants_hall_roof_corners),
    room_data(name="rf_serving_roof",
        corners=rf_serving_roof_corners),
    room_data(name="rf_valley_walk_66",
        corners=rf_valley_walk_66_corners,
        label_=rf_valley_walk_66_label),
    room_data(name="rf_west_wing_roof_64",
        corners=rf_west_wing_roof_64_corners,
        label_=rf_west_wing_roof_64_label,
        doors=rf_west_wing_roof_64_doors),
    room_data(name="rf_wall_walk_65",
        corners=rf_wall_walk_65_corners,
        label_=rf_wall_walk_65_label),
    room_data(name="rf_tower_26",
        corners=rf_tower_26_corners,
        label_=rf_tower_26_label,
        doors=rf_tower_26_doors,
        holes=rf_tower_26_holes),
    room_data(name="rf_tower_38c",
        corners=rf_tower_38c_corners,
        label_=rf_tower_38c_label,
        doors=rf_tower_38c_doors,
        holes=rf_tower_38c_holes),
    room_data(name="rf_tower_39c",
        corners=rf_tower_39c_corners,
        label_=rf_tower_39c_label,
        doors=rf_tower_39c_doors,
        holes=rf_tower_39c_holes),
    room_data(name="rf_tower_40c",
        corners=rf_tower_40c_corners,
        label_=rf_tower_40c_label,
        doors=rf_tower_40c_doors,
        holes=rf_tower_40c_holes)
];

rf_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [rf_main_roof_corners[0] + [-0.25,0], 90, false, 0.5],   // rf_main_roof
    [rf_flat_roof_62_corners[15] + [0.25,-0.5], 0, false, 0.5],   // rf_flat_roof_62
    [rf_main_roof_corners[2] + [0,2], -90, false, 0.5],   // rf_main_roof
    [rf_kitchen_roof_corners[0] + [-1,-3], 90, false, 0.5],   // rf_kitchen_roof
    [rf_priest_roof_corners[3] + [0,-1], -90, false, 0.5],   // rf_priest_roof
    [rf_noble_wing_roof_63_corners[3] + [-0.75,2.5], 180, false, 0.5],   // rf_noble_wing_roof_63
    [rf_noble_wing_roof_63_corners[3] + [2.5,-0.5], 0, false, 0.5],   // rf_noble_wing_roof_63
    [rf_kitchen_roof_corners[1] + [0,-3], -90, false, 0.5],   // rf_kitchen_roof
    [rf_servants_hall_roof_corners[1] + [-1,-2], 90, false, 0.5],   // rf_servants_hall_roof
    [rf_main_roof_corners[5] + [0.5,0], 180, false, 0.5],   // rf_main_roof
    [rf_main_roof_corners[10] + [0,1.5], 180, false, 0.5],   // rf_main_roof
    [rf_west_wing_roof_64_corners[1] + [0,5], -90, false, 0.5],   // rf_west_wing_roof_64
    [rf_west_wing_roof_64_corners[5] + [0,-3], 90, false, 0.5],   // rf_west_wing_roof_64
    [rf_flat_roof_62_corners[6] + [-1.5,0], 0, false, 0.5]   // rf_flat_roof_62
];
rf_stairs = [   // [cells in climbing order, single-cell heading]
    [[rf_flat_roof_62_corners[0] + [1,-1]], [0,1]],
    [[rf_noble_wing_roof_63_corners[0] + [-1,-4]], [0,1]],
    [[rf_serving_roof_corners[2]], [0,1]],
    [[rf_main_roof_corners[15] + [-3,0]], [0,1]],
    [[rf_widow_s_walk_25_corners[2] + [0,3]], [0,1]]
];
rf_garderobes = [];
rf_wall_rings = [];   // walls around solid cores that no room occupies

// =====================================================================
// Basement
// =====================================================================
bs_undercroft_57_corners = f1_servants_hall_47_corners;
bs_undercroft_57_label = ["57", bs_undercroft_57_corners[2] + [2.08,3.02]];
bs_undercroft_57_doors = [[bs_undercroft_57_corners[2] + [2.75,0], 0.5]];

bs_guard_bunk_67_corners = path(bs_undercroft_57_corners[0], [[0,-5], [6,0], [0,5]]);
bs_guard_bunk_67_label = ["67", bs_guard_bunk_67_corners[1] + [2.58,2.02]];
bs_guard_bunk_67_doors = [[bs_guard_bunk_67_corners[0] + [2.75,0], 0.5]];

bs_supply_tunnel_59_corners = path(bs_guard_bunk_67_corners[3], [[0,-4], [2,0], [0,8], [-2,0], [0,-2], [-15,0], [0,-2]]);
bs_supply_tunnel_59_label = ["59", bs_supply_tunnel_59_corners[6] + [6.58,-0.98]];
bs_supply_tunnel_59_doors = [[bs_supply_tunnel_59_corners[7] + [0,0.75], 0.5, false],
    [bs_supply_tunnel_59_corners[2] + [0,3.75], 0.5, false],
    [bs_supply_tunnel_59_corners[4] + [0.2,0], 1.6],
    [bs_supply_tunnel_59_corners[1] + [0.2,0], 1.6],
    bs_guard_bunk_67_doors[0]];

bs_barracks_28_corners = concat([bs_supply_tunnel_59_corners[7]], path(bs_supply_tunnel_59_corners[6], [[-8,0], [0,-4], [3,1], [0,-7], [2,0], [0,7]]));
bs_barracks_28_label = ["28", bs_barracks_28_corners[4] + [-1.42,1.02]];
bs_barracks_28_doors = [[bs_barracks_28_corners[2] + [3.75,0], 0.5],
    [bs_barracks_28_corners[3] + [0,1.75], 0.5, false],
    bs_supply_tunnel_59_doors[0]];

bs_buttery_larder_27_corners = concat([bs_barracks_28_corners[2]], path(bs_barracks_28_corners[1], [[0,5], [-8,0]]));
bs_buttery_larder_27_label = ["27", bs_buttery_larder_27_corners[0] + [3.08,2.02]];
bs_buttery_larder_27_doors = [bs_barracks_28_doors[0]];

bs_armory_29_corners = concat(path(bs_barracks_28_corners[2], [[-3,0], [0,-4]]), [bs_barracks_28_corners[3]]);
bs_armory_29_label = ["29", bs_armory_29_corners[2] + [0.58,1.02]];
bs_armory_29_doors = [bs_barracks_28_doors[1],
    [bs_armory_29_corners[2] + [1.25,0], 0.5]];

bs_tower_40a_corners = path(bs_supply_tunnel_59_corners[1], [[0,-4], [4,0], [0,4]]);
bs_tower_40a_label = ["40a", bs_tower_40a_corners[0] + [1.08,-0.98]];
bs_tower_40a_doors = [[bs_tower_40a_corners[1] + [1.75,0], 0.5],
    bs_supply_tunnel_59_doors[3]];
bs_tower_40a_holes = [path(bs_tower_40a_corners[1] + [1,1], [[2,0], [0,2], [-2,0]])];

bs_tunnel_60_corners = path(bs_tower_40a_corners[2], [[-28,0], [0,2], [-2,0], [0,-2], [-2,0], [0,15], [-2,0], [0,-17], [10,0], [0,-2], [2,0], [0,2], [22,0]]);
bs_tunnel_60_label = ["60", bs_tunnel_60_corners[7] + [0.08,-7.98]];
bs_tunnel_60_doors = [bs_undercroft_57_doors[0],
    [bs_tunnel_60_corners[3] + [0.75,0], 0.5],
    [bs_tunnel_60_corners[7] + [0.75,0], 0.5],
    bs_tower_40a_doors[0]];

bs_ne_tower_base_5c_corners = path(bs_tunnel_60_corners[2], [[0,4], [-4,0], [0,-4]]);
bs_ne_tower_base_5c_label = ["5c", bs_ne_tower_base_5c_corners[2] + [1.08,-0.98]];
bs_ne_tower_base_5c_doors = [bs_armory_29_doors[1],
    bs_tunnel_60_doors[1]];
bs_ne_tower_base_5c_holes = [path(bs_ne_tower_base_5c_corners[3] + [1,1], [[2,0], [0,2], [-2,0]])];

bs_tower_38a_corners = path(bs_tunnel_60_corners[7], [[4,0], [0,4], [-4,0]]);
bs_tower_38a_label = ["38a", bs_tower_38a_corners[3] + [1.08,-0.98]];
bs_tower_38a_doors = [bs_tunnel_60_doors[2],
    [bs_tower_38a_corners[3] + [0.75,0], 0.5]];
bs_tower_38a_holes = [path(bs_tower_38a_corners[0] + [1,1], [[2,0], [0,2], [-2,0]])];

bs_tunnel_60_2_corners = path(bs_tower_38a_corners[3], [[30,0], [0,-3], [2,0], [0,5], [-32,0]]);
bs_tunnel_60_2_label = ["60", bs_tunnel_60_2_corners[1] + [-14.92,1.02]];
bs_tunnel_60_2_doors = [bs_tower_38a_doors[1],
    [bs_tunnel_60_2_corners[2] + [0.75,0], 0.5]];

bs_tower_39a_corners = concat(path(bs_tunnel_60_2_corners[3], [[-4,0], [0,-4]]), [bs_supply_tunnel_59_corners[3]]);
bs_tower_39a_label = ["39a", bs_tower_39a_corners[1] + [1.08,-0.98]];
bs_tower_39a_doors = [bs_tunnel_60_2_doors[1],
    bs_supply_tunnel_59_doors[2]];
bs_tower_39a_holes = [path(bs_tower_39a_corners[2] + [1,1], [[2,0], [0,2], [-2,0]])];

bs_fuel_store_58_corners = path(f1_great_kitchen_43_corners[3], [[-4,0], [0,-5], [4,0]]);
bs_fuel_store_58_label = ["58", bs_fuel_store_58_corners[2] + [1.08,2.02]];

bs_room_corners = path([40,15], [[-2,0], [0,-2], [2,0]]);   // anchor of the Basement plan
bs_room_doors = [bs_supply_tunnel_59_doors[1]];

basement = [
    room_data(name="bs_buttery_larder_27",
        corners=bs_buttery_larder_27_corners,
        label_=bs_buttery_larder_27_label,
        doors=bs_buttery_larder_27_doors),
    room_data(name="bs_armory_29",
        corners=bs_armory_29_corners,
        label_=bs_armory_29_label,
        doors=bs_armory_29_doors),
    room_data(name="bs_barracks_28",
        corners=bs_barracks_28_corners,
        label_=bs_barracks_28_label,
        doors=bs_barracks_28_doors),
    room_data(name="bs_undercroft_57",
        corners=bs_undercroft_57_corners,
        label_=bs_undercroft_57_label,
        doors=bs_undercroft_57_doors),
    room_data(name="bs_fuel_store_58",
        corners=bs_fuel_store_58_corners,
        label_=bs_fuel_store_58_label),
    room_data(name="bs_tunnel_60",
        corners=bs_tunnel_60_corners,
        label_=bs_tunnel_60_label,
        doors=bs_tunnel_60_doors),
    room_data(name="bs_tunnel_60_2",
        corners=bs_tunnel_60_2_corners,
        label_=bs_tunnel_60_2_label,
        doors=bs_tunnel_60_2_doors),
    room_data(name="bs_supply_tunnel_59",
        corners=bs_supply_tunnel_59_corners,
        label_=bs_supply_tunnel_59_label,
        doors=bs_supply_tunnel_59_doors),
    room_data(name="bs_room",
        corners=bs_room_corners,
        doors=bs_room_doors),
    room_data(name="bs_ne_tower_base_5c",
        corners=bs_ne_tower_base_5c_corners,
        label_=bs_ne_tower_base_5c_label,
        doors=bs_ne_tower_base_5c_doors,
        holes=bs_ne_tower_base_5c_holes),
    room_data(name="bs_tower_38a",
        corners=bs_tower_38a_corners,
        label_=bs_tower_38a_label,
        doors=bs_tower_38a_doors,
        holes=bs_tower_38a_holes),
    room_data(name="bs_tower_39a",
        corners=bs_tower_39a_corners,
        label_=bs_tower_39a_label,
        doors=bs_tower_39a_doors,
        holes=bs_tower_39a_holes),
    room_data(name="bs_tower_40a",
        corners=bs_tower_40a_corners,
        label_=bs_tower_40a_label,
        doors=bs_tower_40a_doors,
        holes=bs_tower_40a_holes),
    room_data(name="bs_guard_bunk_67",
        corners=bs_guard_bunk_67_corners,
        label_=bs_guard_bunk_67_label,
        doors=bs_guard_bunk_67_doors)
];

bs_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [bs_barracks_28_corners[4] + [1,0], -90, false, 0.5],   // bs_barracks_28
    [bs_guard_bunk_67_corners[1] + [0,2], -90, false, 0.5],   // bs_guard_bunk_67
    [bs_guard_bunk_67_corners[2] + [-1,1], 90, false, 0.5],   // bs_guard_bunk_67
    [bs_fuel_store_58_corners[3] + [-1,1], 90, true, 0.5],   // bs_fuel_store_58
    [bs_undercroft_57_corners[0] + [-1,-3], 90, true, 0.5],   // bs_undercroft_57
    [bs_armory_29_corners[0] + [-1,-1], 90, true, 0.5],   // bs_armory_29
    [bs_buttery_larder_27_corners[3] + [1,-2], -90, true, 0.5],   // bs_buttery_larder_27
    [bs_barracks_28_corners[4] + [1,-1], -90, true, 0.5],   // bs_barracks_28
    [bs_barracks_28_corners[4], 90, true, 0.5],   // bs_barracks_28
    [bs_buttery_larder_27_corners[3] + [0,-2], 90, true, 0.5],   // bs_buttery_larder_27
    [bs_fuel_store_58_corners[3] + [-1,1], -90, true, 0.5],   // bs_fuel_store_58
    [bs_armory_29_corners[0] + [-1,-2], 180, true, 0.5]   // bs_armory_29
];
bs_arches = [[bs_tunnel_60_corners[7] + [0,-7], bs_tunnel_60_corners[6] + [0,-5]]];   // arched masonry blocks carrying a chimney over a tunnel: [corner, opposite corner]
bs_stairs = [   // [cells in climbing order, single-cell heading]
    [[bs_buttery_larder_27_corners[2] + [-1,-1], bs_buttery_larder_27_corners[2] + [-1,-2]], [0,1]],
    [[bs_undercroft_57_corners[1] + [0,-1], bs_undercroft_57_corners[1] + [0,-2]], [0,1]],
    [[bs_fuel_store_58_corners[2]], [0,1]],
    [[bs_room_corners[0] + [-1,-1], bs_room_corners[0] + [-1,-2]], [0,1]],
    [[bs_tunnel_60_corners[10], bs_tunnel_60_corners[10] + [0,1]], [0,1]],
    [[bs_tunnel_60_corners[10] + [1,0], bs_tunnel_60_corners[10] + [1,1]], [0,1]]
];
bs_garderobes = [];
bs_wall_rings = [];   // walls around solid cores that no room occupies
// ---------------- Scene ------------------------------
FLAT=true;
// ---------------- Windows (arrow slits) ----------------
// Narrow slits in the outer walls, one about every three squares, kept clear of doors, hearths and
// interior walls.  Format and drawing: see map_modeller.scad.  (The present-day house has its own list.)
f1_windows = [
    ["H", 24, 11.38, 11.63, "slit"],
    ["V", 13, 22.38, 22.63, "slit"],
    ["H", 22, 15.87, 16.12, "slit"],
    ["H", 10, 12.875, 13.125, "slit"],
    ["H", 10, 17.875, 18.125, "slit"],
    ["H", 22, 20.375, 20.625, "slit"],
    ["H", 10, 20.38, 20.63, "slit"],
    ["V", 22, 10.87, 11.12, "slit"],
    ["H", 21, 4.875, 5.125, "slit"],
    ["H", 21, 2.37, 2.62, "slit"],
    ["V", 1, 19.38, 19.63, "slit"],
    ["H", 15, 2.37, 2.62, "slit"],
    ["V", 1, 16.37, 16.62, "slit"],
    ["H", 12, 5.37, 5.62, "slit"],
    ["V", 4, 13.37, 13.62, "slit"],
    ["H", 22, 23.215, 23.465, "slit"],
    ["H", 22, 25.875, 26.125, "slit"],
    ["H", 22, 28.535, 28.785, "slit"],
    ["H", 22, 31.875, 32.125, "slit"],
    ["V", 34, 16.875, 17.125, "slit"],
    ["V", 34, 14.375, 14.625, "slit"],
    ["H", 12, 22.875, 23.125, "slit"],
    ["V", 36, 12.88, 13.13, "slit"],
    ["H", 6, 25.372, 25.622, "slit"],
    ["H", 6, 28.367, 28.617, "slit"],
    ["V", 24, 7.373, 7.623, "slit"],
    ["V", 24, 10.367, 10.617, "slit"],
    ["H", 6, 31.38, 31.63, "slit"],
    ["H", 6, 34.37, 34.62, "slit"],
    ["H", 8, 9.875, 10.125, "slit"],
    ["V", 8, 9.87, 10.12, "slit"],
    ["V", 12, 8.87, 9.12, "slit"],
    ["H", 25, 7.875, 8.125, "slit"],
    ["V", 6, 22.88, 23.13, "slit"],
    ["H", 22, 35.88, 36.13, "slit"],
    ["H", 18, 35.88, 36.13, "slit"],
    ["V", 38, 19.875, 20.125, "slit"],
    ["H", 10, 37.88, 38.13, "slit"],
    ["H", 6, 37.88, 38.13, "slit"],
    ["V", 40, 7.875, 8.125, "slit"]
];

f2_windows = [
    ["H", 21, 11.875, 12.125, "slit"],
    ["V", 10, 16.38, 16.63, "slit"],
    ["V", 10, 19.37, 19.62, "slit"],
    ["V", 10, 13.375, 13.625, "slit"],
    ["H", 22, 15.87, 16.12, "slit"],
    ["H", 22, 19.875, 20.125, "slit"],
    ["H", 22, 23.215, 23.465, "slit"],
    ["H", 22, 25.875, 26.125, "slit"],
    ["H", 22, 28.535, 28.785, "slit"],
    ["H", 21, 23.215, 23.465, "slit"],
    ["H", 21, 25.875, 26.125, "slit"],
    ["H", 21, 28.535, 28.785, "slit"],
    ["V", 22, 14.875, 15.125, "slit"],
    ["H", 10, 18.133, 18.383, "slit"],
    ["H", 10, 20.628, 20.878, "slit"],
    ["V", 22, 11.37, 11.62, "slit"],
    ["H", 10, 15.875, 16.125, "slit"],
    ["H", 22, 31.875, 32.125, "slit"],
    ["V", 30, 14.133, 14.383, "slit"],
    ["V", 30, 16.628, 16.878, "slit"],
    ["V", 30, 19.87, 20.12, "slit"],
    ["V", 34, 14.13, 14.38, "slit"],
    ["V", 34, 16.62, 16.87, "slit"],
    ["V", 36, 12.88, 13.13, "slit"],
    ["V", 30, 10.375, 10.625, "slit"],
    ["H", 6, 31.373, 31.623, "slit"],
    ["H", 6, 34.367, 34.617, "slit"],
    ["V", 30, 7.37, 7.62, "slit"],
    ["H", 12, 8.87, 9.12, "slit"],
    ["H", 8, 9.875, 10.125, "slit"],
    ["V", 8, 9.875, 10.125, "slit"],
    ["V", 12, 8.87, 9.12, "slit"],
    ["H", 25, 7.875, 8.125, "slit"],
    ["H", 21, 7.87, 8.12, "slit"],
    ["V", 6, 22.875, 23.125, "slit"],
    ["V", 10, 22.88, 23.13, "slit"],
    ["H", 22, 35.88, 36.13, "slit"],
    ["H", 18, 35.88, 36.13, "slit"],
    ["V", 38, 19.875, 20.125, "slit"],
    ["H", 10, 37.88, 38.13, "slit"],
    ["H", 6, 37.88, 38.13, "slit"],
    ["V", 40, 7.875, 8.125, "slit"],
    ["H", 10, 13.375, 13.625, "slit"]
];

f3_windows = [
    ["H", 19, 12.87, 13.12, "slit"],
    ["V", 12, 17.38, 17.63, "slit"],
    ["H", 13, 12.87, 13.12, "slit"],
    ["V", 12, 14.37, 14.62, "slit"],
    ["H", 20, 15.87, 16.12, "slit"],
    ["H", 20, 19.88, 20.13, "slit"],
    ["V", 22, 17.88, 18.13, "slit"],
    ["H", 12, 14.87, 15.12, "slit"],
    ["H", 10, 18.375, 18.625, "slit"],
    ["V", 21, 11.87, 12.12, "slit"],
    ["V", 22, 14.37, 14.62, "slit"],
    ["H", 12, 9.875, 10.125, "slit"],
    ["H", 8, 9.875, 10.125, "slit"],
    ["V", 8, 9.875, 10.125, "slit"],
    ["V", 12, 9.875, 10.125, "slit"],
    ["H", 25, 7.875, 8.125, "slit"],
    ["H", 21, 7.875, 8.125, "slit"],
    ["V", 6, 22.875, 23.125, "slit"],
    ["V", 10, 22.875, 23.125, "slit"],
    ["H", 22, 35.875, 36.125, "slit"],
    ["H", 18, 35.875, 36.125, "slit"],
    ["V", 34, 19.875, 20.125, "slit"],
    ["V", 38, 19.875, 20.125, "slit"],
    ["H", 10, 37.875, 38.125, "slit"],
    ["H", 6, 37.875, 38.125, "slit"],
    ["V", 36, 7.875, 8.125, "slit"],
    ["V", 40, 7.875, 8.125, "slit"]
];
bs_windows = [];
rf_windows = [];

flat = !is_undef(FLAT) && FLAT;

// flat (2D) plan colours, the same on every floor
plan_wall_color = "#333333";
plan_grid_color = "lightgray";

// A railing: the stretch of wall from a to b (grid points on one row or column)
// is cut away above railing_h in 3D, and left off entirely on the flat plan.
// The ends stay solid, so the walls at either end of the run still meet it.
railing_h = wall_height * 0.3;   // about 3 ft
module railing_cuts(railings)
{
    for (r = railings) {
        a = real_point(r[0]);
        b = real_point(r[1]);
        lo = [min(a[0], b[0]), min(a[1], b[1])];
        hi = [max(a[0], b[0]), max(a[1], b[1])];
        horiz = hi[0] - lo[0] > hi[1] - lo[1];
        pad = horiz ? [wall_thick, -2 * wall_thick] : [-2 * wall_thick, wall_thick];   // shrink along the run, widen across it
        if (flat)
            translate(lo + pad) square(hi - lo - 2 * pad);
        else
            translate(concat(lo + pad, [slab_thick + railing_h])) cube(concat(hi - lo - 2 * pad, [wall_height]));
    }
}

module show_floor(rooms, stacks, stairs, garderobes, rings, wall_color, floor_color, grid_color, roof=false, title="", arches=[], windows=[], railings=[])
{
    difference() {
        build(grid_w, grid_h, rooms, wall_color=flat ? plan_wall_color : wall_color, floor_color=floor_color, grid_color=flat ? plan_grid_color : grid_color, threedee=!flat, windows=windows);
        railing_cuts(railings);
    }
    floor_features(rooms, stacks, stairs, garderobes, rings, roof=roof, wall_color=flat ? plan_wall_color : wall_color, threedee=!flat, arches=arches);
    // flat plans share one colour scheme; the floor is named by a coloured title instead
    if (flat && title != "")
        color(wall_color == "yellow" ? "goldenrod" : wall_color) translate([min([for (rm = rooms) for (c = corners(rm)) real_point(c)[0]]),
                   max([for (rm = rooms) for (c = corners(rm)) real_point(c)[1]]) + 6])
            text(title, size = 12);
    // legend for the windows (doors are plain gaps; windows have a coloured line across the gap)
    if (flat && len(windows) > 0) {
        lx = min([for (rm = rooms) for (c = corners(rm)) real_point(c)[0]]) + 105;
        ly = max([for (rm = rooms) for (c = corners(rm)) real_point(c)[1]]) + 6;
        color("deepskyblue") translate([lx, ly + 7]) square([8, 1.4]);
        color("black") translate([lx + 11, ly + 5.5]) text("arrow slit (door = plain gap)", size = 4);
    }
}

module show(which)
{
    if (which == "basement")
        show_floor(basement, bs_stacks, bs_stairs, bs_garderobes, bs_wall_rings, "dimgray", "white", "dimgray", arches=bs_arches, title="BASEMENT");
    else if (which == "first")
        show_floor(first_floor, f1_stacks, f1_stairs, f1_garderobes, f1_wall_rings, "blue", "white", "blue", title="FIRST FLOOR", windows=f1_windows);
    else if (which == "second")
        show_floor(second_floor, f2_stacks, f2_stairs, f2_garderobes, f2_wall_rings, "green", "white", "green", title="SECOND FLOOR", windows=f2_windows, railings=f2_railings);
    else if (which == "third")
        show_floor(third_floor, f3_stacks, f3_stairs, f3_garderobes, f3_wall_rings, "yellow", "white", "yellow", title="THIRD FLOOR", windows=f3_windows);
    else if (which == "roofs")
        show_floor(roofs, rf_stacks, rf_stairs, rf_garderobes, rf_wall_rings, "red", "white", "red", roof=true, title="ROOFS");
}

pitch_x = 1200;
pitch_y = 800;
if (is_undef(FLOOR)) {
    show("first");
    translate([pitch_x, 0, 0]) show("second");
    translate([0, pitch_y, 0]) show("third");
    translate([pitch_x, pitch_y, 0]) show("roofs");
    translate([2 * pitch_x, 0, 0]) show("basement");
} else {
    show(FLOOR);
}
