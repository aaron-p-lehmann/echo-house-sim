// =====================================================================
// Echo House -- PRESENT-DAY layout (rooms 1-31), in the same style as
// echo_house_antiquity_relative.scad.
//
// The room outlines, labels and doors are from echo_house_original_layout.scad
// (still defined from each other's corners).  On top of that, like the
// antiquity file: the grid and room numbers are embossed in each floor by
// build(), and the ancient chimneys are in place, each hung off a corner of the
// room it stands in (see echo_house_features.scad).
//
// Six doors moved to make room for the chimneys:
//   * dining room <-> music room: the wide stage opening east of the stack 5 chimney, a normal door west of it
//   * southeast sitting room <-> hallway: moved south, clear of the bath hearth
//   * parlor <-> first floor hall: moved south, clear of the waiting-room / hall hearths
//   * stair guest bedroom <-> second floor hall: moved south, clear of the guest 14 hearth
//   * southeast <-> northeast sitting room: moved east, clear of a chimney breast
//   * foyer <-> coat closet: moved north, clear of the foyer / vestibule hearth
//
// Two rooms changed to follow the antiquity house: the wall between the dining
// room and the music room moved south one square (music room 3x3, dining room
// 3x4), and the west sitting room no longer has a door into the dining room.
// The east end of the second-floor hall is walled off as the small guest room (room 68),
// which carries the foyer chimney's hearth.  The roof is pitched, so the attic sheet holds only the
// widow's walk, the tower chamber and a pier for every chimney (each on a small plinth, set on the
// cell it rises from); a chimney that ended under a room above is carried up through it as a plain breast.
//
// Render one floor:   openscad -D 'FLOOR="first"' echo_house_present_layout.scad
//   FLOOR = "cavity" | "basement" | "first" | "second" | "third" | "attic"
// Flat 2-D plan view: add -D FLAT=true.   Without FLOOR all floors are tiled.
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

grid_start_x = -1;   // the 4x4 tower reaches one square east of the origin; the grid is drawn from there
grid_w = 17;   // squares, east to west
grid_h = 18;   // squares, north to south

include <map_modeller.scad>
include <echo_house_features.scad>

roof_pier_plinth = true;   // roof piers stand on a small plinth, since the pitched roof is not modelled here

// ---------------- Data ------------------------------
porch_corners = path(
        [3,4], [[0,-1], [2,0], [0,-1], [4,0], [0,-1], [3,0],
        [0,-1], [2,0], [0,1], [1,0], [0,15], [-5,0]]); // starts at upper left
porch_label = ["1", porch_corners[4] + [2,0]];
gallery_corners = path(porch_corners[0], [[2,0], [0,1], [1,0], [0,1], [-3,0]]);
gallery_label = ["4", porch_corners[0] + [1,1]];
tower_base_corners = path(porch_corners[0] + [-4,-2], [[4,0], [0,4], [-4,0]]);   // 4x4, same SW corner as before
tower_base_label = ["5a", tower_base_corners[0] + [2,2]];
coat_closet_corners = path(gallery_corners[1], [[1,0], [0,1], [-1,0]]);
foyer_corners = path(coat_closet_corners[1], [[2,0], [0,3], [-2,0]]);
foyer_label = ["2", foyer_corners[0] + [1,1]];
west_sitting_room_corners = concat(path(foyer_corners[1], [[2,0], [0,3]]), [foyer_corners[2]]);
west_sitting_room_label = ["6", west_sitting_room_corners[0] + [1,1]];
music_room_corners = path(west_sitting_room_corners[1], [[3,0], [0,3], [-3,0]]);   // 3x3: the dividing wall moved south one square
music_room_label = ["12", music_room_corners[0] + [1,1]];
dining_room_corners = concat([music_room_corners[3]], path(music_room_corners[2], [[0,4], [-3,0]]));   // 3x4
dining_room_label = ["11", dining_room_corners[0] + [1,3]];
kitchen_corners = concat([dining_room_corners[3]], path(dining_room_corners[2], [[0,2], [-3,0]]));
kitchen_label = ["10", kitchen_corners[0] + [.5,.5]];
back_stairway_corners = path(kitchen_corners[3] + [1,0], [[1,0], [0,2], [-2,0], [0,-1], [1,0]]);
kitchen_closet_corners = [kitchen_corners[3], back_stairway_corners[0], back_stairway_corners[5], back_stairway_corners[4]];
first_floor_hall_closet_corners = [kitchen_closet_corners[0] + [-1,0], kitchen_closet_corners[0], back_stairway_corners[3], back_stairway_corners[3] + [-1,0]];
ballroom_closet_corners = concat([first_floor_hall_closet_corners[3]], path(first_floor_hall_closet_corners[2], [[0,1], [-1,0]]));
parlor_corners = concat([foyer_corners[3] + [-1,0]], path(foyer_corners[2], [[0,3], [-3,0]]));
parlor_label = ["3", parlor_corners[0] + [2,2]];
ballroom_corners = [parlor_corners[3], parlor_corners[2], parlor_corners[2] + [0,3], parlor_corners[2] + [1,3], ballroom_closet_corners[3], ballroom_closet_corners[3] + [-4,0]];
ballroom_label = ["8", ballroom_corners[0] + [2,2]];
first_floor_hall_corners = [west_sitting_room_corners[3], west_sitting_room_corners[2], kitchen_corners[3], ballroom_corners[2]];
first_floor_hall_label = ["9", first_floor_hall_corners[0] + [1,2]];
northeast_sitting_room_corners = path(porch_corners[0] + [-2,2], [[3,0], [0,3], [-3,0]]);
northeast_sitting_room_label = ["6", northeast_sitting_room_corners[0] + [1,1]];
southeast_sitting_room_corners = concat([northeast_sitting_room_corners[3]], path(northeast_sitting_room_corners[2], [[0,3], [-3,0]]));
southeast_sitting_room_label = ["6", southeast_sitting_room_corners[0] + [2,2]];
conservatory_corners = path(southeast_sitting_room_corners[3], [[4,0], [0,3], [-3,0], [-1,-1]]);
conservatory_circles = [[conservatory_corners[3] + [0,-1], 1]];
conservatory_label = ["7", conservatory_corners[0] + [1,2]];
hallway_corners = [northeast_sitting_room_corners[1], gallery_corners[4], foyer_corners[3], parlor_corners[0], conservatory_corners[1], southeast_sitting_room_corners[2]];

// Doors
gallery_doors = [
    [gallery_corners[4] + [-1,0], .5, true], // hallway
    [gallery_corners[0] + [0,1], .5, false]];// Tower
foyer_doors = [
    [foyer_corners[0] + [1,0], .5], // front door
    [west_sitting_room_corners[0] + [0,.8], .5, false], // west sitting room
    [parlor_corners[0] + [2,0], .5], // parlor
    [foyer_corners[0] + [0,.5], .5, false], // coat closet (v8 had .6; .5 clears the foyer / vestibule hearth without cutting the corner)
    [foyer_corners[0] + [0,2.5], .5, false]]; // hallway
coat_closet_doors = [foyer_doors[3]];
west_sitting_room_doors = [
    [west_sitting_room_corners[3] + [.7,0], .5], // first floor hall
     foyer_doors[1]];
music_room_doors = [
    [music_room_corners[3] + [.5,0], .8], // stage curtain: the wide opening, east of the stack 5 chimney (clear of the west sitting room's SW corner post)
    [music_room_corners[2] + [-.5,0], .5]]; // dining room: a normal door, west of the stack 5 chimney
dining_room_doors = [
     music_room_doors[1], // music room
     music_room_doors[0], // stage curtain
    [dining_room_corners[3] + [.7,0], .5], // kitchen
    [first_floor_hall_corners[1] + [0,.5], .5, false]]; // first floor hall
kitchen_doors = [
     dining_room_doors[2],
    [kitchen_corners[1] + [0,.5], .5, false], // porch (v8 had it at the SW corner, cutting both walls; clear of the corner and the hearth)
    [back_stairway_corners[0] + [.2,0], .3], // back stairway
    [kitchen_closet_corners[0] + [.3,0], .5], // kitchen closet
    [first_floor_hall_corners[2] + [0,-.5], .5, false]];
back_stairway_doors = [kitchen_doors[2]];
kitchen_closet_doors = [kitchen_doors[3]];
first_floor_hall_doors = [
     west_sitting_room_doors[0],
     dining_room_doors[3],
     kitchen_doors[4],
    [first_floor_hall_closet_corners[0] + [.5,0], .5], // first floor hall closet
    [ballroom_corners[1] + [0,.5], .5, false],
    [parlor_corners[1] + [0,1.75], .5, false]]; // ballroom (moved south to clear the waiting-room / hall hearths)
first_floor_hall_closet_doors = [first_floor_hall_doors[3]];
ballroom_doors = [
    [ballroom_corners[0] + [2,0], .7], // parlor
     first_floor_hall_doors[4], 
    [ballroom_closet_corners[0] + [0,.5], .5, false], // ballroom closet
    [ballroom_corners[0] + [0,.5], .5, false]]; // hallway
ballroom_closet_doors = [ballroom_doors[2]];
conservatory_doors = [[conservatory_corners[1] + [-.2,0], .3]]; // hallway
hallway_doors = [
     gallery_doors[0],
     foyer_doors[4],
    [parlor_corners[0] + [0,.5], .5, false], // parlor
     ballroom_doors[3],
     conservatory_doors[0],
    [southeast_sitting_room_corners[1] + [0,1.75], .5, false], // southeast sitting room (moved south to clear the bath hearth)
    [northeast_sitting_room_corners[1] + [0,.5], .5, false]]; // northeast sitting room
southeast_sitting_room_doors = [
    [southeast_sitting_room_corners[0] + [1,0], .5], // northeast sitting room (moved east to clear a chimney breast)
     hallway_doors[5]];
northeast_sitting_room_doors = [hallway_doors[6], southeast_sitting_room_doors[0]];
parlor_doors = [foyer_doors[2], first_floor_hall_doors[5], ballroom_doors[0], hallway_doors[2]];
tower_base_doors = [gallery_doors[1]];

first_floor = [
    room_data(
        name="porch",
        label_=porch_label,
        corners=porch_corners,
        has_walls=false),
    room_data(
        name="tower base",
        label_=tower_base_label,
        doors=tower_base_doors,
        corners=tower_base_corners),
    room_data(
        name="foyer",
        label_=foyer_label,
        doors=foyer_doors,
        corners=foyer_corners),
    room_data(
        name="parlor",
        label_=parlor_label,
        doors=parlor_doors,
        corners=parlor_corners),
    room_data(
        name="gallery",
        label_=gallery_label,
        doors=gallery_doors,
        corners=gallery_corners),
    room_data(
        name="coat closet",
        doors=coat_closet_doors,
        corners=coat_closet_corners),
    room_data(
        name="northeast sitting room",
        label_=northeast_sitting_room_label,
        doors=northeast_sitting_room_doors,
        corners=northeast_sitting_room_corners),
    room_data(
        name="southeast sitting room",
        label_=southeast_sitting_room_label,
        doors=southeast_sitting_room_doors,
        corners=southeast_sitting_room_corners),
    room_data(
        name="west sitting room",
        label_=west_sitting_room_label,
        doors=west_sitting_room_doors,
        corners=west_sitting_room_corners),
    room_data(
        name="hallway",
        doors=hallway_doors,
        corners=hallway_corners),
    room_data(
        name="conservatory",
        label_=conservatory_label,
        doors=conservatory_doors,
        circles=conservatory_circles,
        corners=conservatory_corners),
    room_data(
        name="ballroom",
        label_=ballroom_label,
        doors=ballroom_doors,
        corners=ballroom_corners),
    room_data(
        name="ballroom closet",
        doors=ballroom_closet_doors,
        corners=ballroom_closet_corners),
    room_data(
        name="first floor hall",
        label_=first_floor_hall_label,
        doors=first_floor_hall_doors,
        corners=first_floor_hall_corners),
    room_data(
        name="first floor hall closet",
        doors=first_floor_hall_closet_doors,
        corners=first_floor_hall_closet_corners),
    room_data(
        name="kitchen",
        label_=kitchen_label,
        doors=kitchen_doors,
        corners=kitchen_corners),
    room_data(
        name="kitchen closet",
        doors=kitchen_closet_doors,
        corners=kitchen_closet_corners),
    room_data(
        name="back stairway",
        doors=back_stairway_doors,
        corners=back_stairway_corners),
    room_data(
        name="dining room",
        label_=dining_room_label,
        doors=dining_room_doors,
        corners=dining_room_corners),
    room_data(
        name="music room",
        label_=music_room_label,
        doors=music_room_doors,
        corners=music_room_corners)
];
    
// Note, I've swapped the west guest bedroom and the office
tower_heights_1_corners = tower_base_corners;
tower_heights_1_label = ["5b", tower_base_label[1]];
front_gable_corners = path(
    porch_corners[0], [[0,-2], [5,0], [0,2]]); // starts at upper left; narrower than the book
// The hall's east stub (x3..6, y4..6) is now the small guest room, so the hall starts at x6 (corner 0) and ends at (6,6) (corner 11).
second_floor_hall_corners = concat([gallery_corners[0] + [3,0], foyer_corners[1], foyer_corners[2]], path(foyer_corners[3], [[0,3], [2,0], [0,-3], [1,0], [0,5], [-4,0], [0,-5], [-1,0], [0,-1], [2,0]]));   // takes in the NW square of the east guest bedroom (14), so the small guest room can reach the hall
second_floor_hall_label = ["13", second_floor_hall_corners[9] + [1,-1]];
second_floor_balcony_corners = path(second_floor_hall_corners[0], [[2,0], [0,3], [-2,0]]);
// Small guest room: 3x2 room over the vestibule, with the hearth on its west wall (the foyer chimney).  Not in the book.
small_guest_room_corners = concat([second_floor_hall_corners[13]], path(second_floor_hall_corners[13] + [-3,0], [[0,-2], [3,0]]));
small_guest_room_label = ["68", small_guest_room_corners[2] + [1,.5]];
small_guest_room_doors = [[small_guest_room_corners[0] + [-1.5,0], .4]];   // south wall, central square, onto the hall square
stair_guest_bedroom_corners = concat([second_floor_hall_corners[3]], path(second_floor_hall_corners[2], [[0,2], [-2,0]]));
stair_guest_bedroom_label = ["14", stair_guest_bedroom_corners[0] + [.5,.5]];
west_guest_bedroom_corners = concat([foyer_corners[1]], path(music_room_corners[1], [[0,3], [-5,0]]));
west_guest_bedroom_label = ["14", west_guest_bedroom_corners[0] + [2,2]];
office_corners = [stair_guest_bedroom_corners[1] + [1,0], west_guest_bedroom_corners[2], kitchen_corners[1], second_floor_hall_corners[8] + [0,-1]];
office_label = ["18", office_corners[0] + [2,2]];
master_bath_corners = [office_corners[3], office_corners[2], kitchen_corners[2], back_stairway_corners[1], back_stairway_corners[2], back_stairway_corners[3] + [-1,0]];
master_bath_label = ["17", master_bath_corners[0] + [2,1]];
exterior_balcony_corners = concat(path(porch_corners[0], [[0,-2], [6,0], [0,-2], [5,0], [0,15]]),
[master_bath_corners[4], master_bath_corners[3], master_bath_corners[2], master_bath_corners[1], west_guest_bedroom_corners[1]]); // extended to include both gables, as well
exterior_balcony_label = ["19", exterior_balcony_corners[3] + [2,2]];
east_guest_bedroom_corners = concat([northeast_sitting_room_corners[0], second_floor_hall_corners[12], second_floor_hall_corners[11]], path(second_floor_hall_corners[10], [[0,2], [-4,0]]));   // minus its NW square

east_guest_bedroom_label = ["14", east_guest_bedroom_corners[0] + [1.25,1.25]];
morning_room_corners = [east_guest_bedroom_corners[5], east_guest_bedroom_corners[4], conservatory_corners[2], conservatory_corners[3], conservatory_corners[4]];
morning_room_circles = [conservatory_circles[0]];
morning_room_label = ["15", morning_room_corners[0] + [1.25,3]];
//master_bedroom_corners = concat(path(morning_room_corners[2] + [0,-2], [[4,0]]), [ballroom_closet_corners[2], ballroom_corners[3]]);
master_bedroom_corners = [second_floor_hall_corners[9], second_floor_hall_corners[8], ballroom_corners[5] + [4,0], ballroom_corners[5]];
master_bedroom_label = ["16", master_bedroom_corners[0] + [2,2]];
second_floor_stair_corners = [stair_guest_bedroom_corners[3], stair_guest_bedroom_corners[2], second_floor_hall_corners[5], second_floor_hall_corners[4]];

// Joseph, 2026-12-13: no door between the east guest bedroom and the morning room (it was at east_guest_bedroom_corners[5] + [1,0])
east_guest_bedroom_doors = [[east_guest_bedroom_corners[3] + [0,1], .2, false]]; // second floor hall
morning_room_doors = [
                      [master_bedroom_corners[0] + [0,-1.5], .2, false], // second floor hall (Joseph, 2026-12-13: moved one square down)
                      [master_bedroom_corners[0] + [0,.5], .2, false]]; // master bedroom
master_bedroom_doors = [[master_bedroom_corners[0] + [2,0], .2, true], // second floor hall
                        [master_bedroom_corners[1] + [0,.5], .2, false], // master bath
                        morning_room_doors[1]];
master_bath_doors = [[master_bath_corners[0] + [2,0], .2, true], // office, not in the book
                     master_bedroom_doors[1],
                     [master_bath_corners[0] + [0,.5], .2, false]]; // second floor hall
office_doors = [master_bath_doors[0], // removed door connecting 18 and 14, guests have no reason to be in the office
                [office_corners[3] + [0,-2], .2, false]]; // second floor hall
west_guest_bedroom_doors = [[west_guest_bedroom_corners[0] + [2,0], .4, true], // exterior balcony
                            [west_guest_bedroom_corners[3] + [.5,0], .2, true]]; //second floor hall
stair_guest_bedroom_doors = [[stair_guest_bedroom_corners[1] + [0,1.5], .2, false], // second floor hall - west; not in the book (moved south to clear the guest 14 hearth)                            
                             [stair_guest_bedroom_corners[3] + [0,-.5], .2, false]]; // second floor hall - east
second_floor_stair_doors = [[second_floor_stair_corners[1] + [0,.3], .2, false]]; // second floor hall
second_floor_hall_doors = [small_guest_room_doors[0],
                           east_guest_bedroom_doors[0],
                           morning_room_doors[0],
                           master_bedroom_doors[0],
                           master_bath_doors[2],
                           office_doors[1],
                           west_guest_bedroom_doors[1],
                           stair_guest_bedroom_doors[0],
                           stair_guest_bedroom_doors[1]];
exterior_balcony_doors = [west_guest_bedroom_doors[0]];

second_floor = [
    room_data(
        name="tower heights a",
        label_=tower_heights_1_label,
        corners=tower_heights_1_corners),
    room_data(
        name="second floor hall",
        label_=second_floor_hall_label,
        corners=second_floor_hall_corners,
        doors=second_floor_hall_doors,
        holes=[second_floor_balcony_corners]),
    room_data(
        name="small guest room",
        label_=small_guest_room_label,
        doors=small_guest_room_doors,
        corners=small_guest_room_corners),
    room_data(
        name="stair guest bedroom",
        label_=stair_guest_bedroom_label,
        doors=stair_guest_bedroom_doors,
       corners=stair_guest_bedroom_corners),
    room_data(
        name="second floor stair",
        doors=second_floor_stair_doors,
        corners=second_floor_stair_corners),
    room_data(
        name="office",
        label_=office_label,
        doors=office_doors,
        corners=office_corners),
    room_data(
        name="west guest bedroom",
        label_=west_guest_bedroom_label,
        doors=west_guest_bedroom_doors,
        corners=west_guest_bedroom_corners),
    room_data(
        name="exterior balcony",
        label_=exterior_balcony_label,
        doors=exterior_balcony_doors,
        corners=exterior_balcony_corners,
        has_walls=false),
    room_data(
        name="master bathroom",
        label_=master_bath_label,
        doors=master_bath_doors,
        corners=master_bath_corners),
    room_data(
        name="master bedroom",
        label_=master_bedroom_label,
        doors=master_bedroom_doors,
        corners=master_bedroom_corners),
    room_data(
        name="morning room",
        label_=morning_room_label,
        corners=morning_room_corners,
        doors=morning_room_doors,
        circles=morning_room_circles),
    room_data(
        name="east guest bedroom",
        label_=east_guest_bedroom_label,
        doors=east_guest_bedroom_doors,
        corners=east_guest_bedroom_corners),
];

// Third Floor
tower_heights_2_corners = tower_heights_1_corners;
tower_heights_2_label = ["5b", tower_heights_1_label[1]];

// Start the third floor in the upper right.  This is because the book isn't clear about where the floors line up, so
// we'll start at the chimney
second_floor_stair_third_floor_landing_corners = path(second_floor_stair_corners[0] + [0,-1], [[1,0], [0,1], [1,0], [0,1], [-2,0]]);  // this landing looks down onto the second floor, so it's plan is based on that stairway, so it's weird.
second_floor_stair_third_floor_overlook_corners = path(second_floor_stair_corners[0], [[2,0], [0,1], [-2,0]]);
third_floor_stair_corners = path(second_floor_stair_third_floor_landing_corners[1], [[2,0], [0,2], [-1,0], [0,-1], [-1,0]]);
third_floor_hall_corners = path(third_floor_stair_corners[1], [[-3,0], [0,3], [-1,0], [0,-5], [3,0], [0,1], [1,0]]);   // takes in the nursery's NE square and the family room's SE square, so both open onto it
third_floor_hall_label = ["20", third_floor_hall_corners[1] + [-.5,-1]];
childrens_bedroom_corners = path(master_bath_corners[2], [[-1,0], [0,1], [-3,0], [0,-7], [4,0], [0,5]]);
childrens_bedroom_label = ["23", childrens_bedroom_corners[4] + [2,2]];
nursery_corners = path(childrens_bedroom_corners[3], [[-4,0], [0,-3], [1,0], [0,-1], [3,0]]);   // NE square belongs to the hall
nursery_label = ["24", nursery_corners[2] + [2,1]];
agathas_bedroom_corners = path(nursery_corners[1] + [0,-1], [[-2,0], [0,-3], [2,0]]);
agathas_bedroom_label = ["21", agathas_bedroom_corners[2] + [.75,2]];
victros_bedroom_corners = concat([agathas_bedroom_corners[3]], path(agathas_bedroom_corners[2], [[0,-3], [2,0]]));
victros_bedroom_label = ["21", victros_bedroom_corners[2] + [.75,2]];
// Starting here, we can get back to starting in the lower-left
family_room_corners = path(third_floor_hall_corners[6], [[0,-1], [-1,0], [0,-1], [1,0], [0,-1], [3,0], [0,1], [1,0], [0,2], [-4,0]]);   // SE square is hall
family_room_label = ["22", family_room_corners[3] + [2,0]];

third_floor_hall_doors = [[third_floor_hall_corners[7] + [-.5,0], .5], // family room
                          [third_floor_hall_corners[0] + [0,-.5], .3, false], // childrens bedroom: centre of the wall between them
                          [third_floor_stair_corners[0] + [.5,0], .5], // third floor stair
                          [third_floor_hall_corners[1] + [.5,0], .5], // second floor stair's third floor landing, on its lower left square
                          [victros_bedroom_corners[3] + [0, .5], .5, false], // Victro's bedroom
                          [agathas_bedroom_corners[3] + [0, .5], .5, false]]; // Agatha's bedroom
agathas_bedroom_doors = [third_floor_hall_doors[5],
                          [agathas_bedroom_corners[0] + [0, -.5], .5, false]]; // nursery
victros_bedroom_doors = [third_floor_hall_doors[4]];
third_floor_stair_doors = [third_floor_hall_doors[2]];
second_floor_stair_third_floor_landing_doors = [third_floor_hall_doors[3]];
family_room_doors = [third_floor_hall_doors[0]];   // no door to the north
childrens_bedroom_doors = [[nursery_corners[0] + [0,-1.5], .5, false], third_floor_hall_doors[1]]; // nursery, third floor hall
nursery_doors = [agathas_bedroom_doors[1], childrens_bedroom_doors[0]];


third_floor = [
    room_data(
        name="tower heights 2",
        label_=tower_heights_2_label,
        corners=tower_heights_2_corners),
    room_data(
        name="children's bedroom",
        label_=childrens_bedroom_label,
        corners=childrens_bedroom_corners,
        doors=childrens_bedroom_doors),
    room_data(
        name="nursery",
        label_=nursery_label,
        corners=nursery_corners,
        doors=nursery_doors),
    room_data(
        name="agatha's bedroom",
        label_=agathas_bedroom_label,
        corners=agathas_bedroom_corners,
        doors=agathas_bedroom_doors),
    room_data(
        name="victro's bedroom",
        label_=victros_bedroom_label,
        corners=victros_bedroom_corners,
        doors=victros_bedroom_doors),
    room_data(
        name="third floor hall",
        label_=third_floor_hall_label,
        corners=third_floor_hall_corners,
        doors=third_floor_hall_doors),
    room_data(
        name="family room",
        label_=family_room_label,
        corners=family_room_corners,
        doors=family_room_doors),
    room_data(
        name="third floor stair",
        corners=third_floor_stair_corners,
        doors=third_floor_stair_doors),
//    room_data(
//        name="second floor stair landing on the third floor",
//        corners=second_floor_stair_third_floor_landing_corners,
//        doors=second_floor_stair_third_floor_landing_doors,
//        holes=[second_floor_stair_third_floor_overlook_corners]),
];

// attic
tower_chamber_corners = tower_heights_2_corners;
tower_chamber_label = ["26", tower_heights_2_label[1]];
widows_walk_corners = path(third_floor_stair_corners[2], [[0,3], [-2,0], [0,-7], [2,0], [0,3], [-1,0], [0,1]]);
widows_walk_label = ["25", widows_walk_corners[0] + [-1,1]];
attic = [
    room_data(
        name="tower chamber",
        label_=tower_chamber_label,
        corners=tower_chamber_corners),
    room_data(
        name="widow's walk",
        label_=widows_walk_label,
        corners=widows_walk_corners)
];

// basement
buried_tower_corners = tower_chamber_corners;
buried_tower_label = ["30", tower_chamber_label[1]];
buried_ruins_corners = path(buried_tower_corners[0] + [4,2], [[3,0], [-2,2], [0, 4], [-3,0], [0,-4], [2,0]]);
buried_ruins_label = ["29", buried_ruins_corners[6] + [-1,1.5]];
storage_corners = concat(path(buried_ruins_corners[2], [[8,2], [0,2]]), [buried_ruins_corners[3]]);
storage_label = ["28", storage_corners[2] + [-3,-1]];
wine_cellar_corners = [storage_corners[3], storage_corners[2], back_stairway_corners[2], back_stairway_corners[2] + [-8,0]];
wine_cellar_label = ["27", wine_cellar_corners[0] + [3,2]];

buried_tower_doors = [[buried_tower_corners[1] + [0,2.5], .5, false]];
buried_ruins_doors = [buried_tower_doors[0],
                      [buried_ruins_corners[3] + [0,-2], .5, false]]; // storage
storage_doors = [buried_ruins_doors[1],
                 [storage_corners[3] + [3,0], .5, true]]; // wine cellar
wine_cellar_doors = [storage_doors[1]];

basement = [
    room_data(
        name="buried tower",
        label_=buried_tower_label,
        doors=buried_tower_doors,
        corners=buried_tower_corners),
    room_data(
        name="buried ruins",
        label_=buried_ruins_label,
        doors=buried_ruins_doors,
        corners=buried_ruins_corners),
    room_data(
        name="storage",
        label_=storage_label,
        doors=storage_doors,
        corners=storage_corners),
    room_data(
        name="wine cellar",
        label_=wine_cellar_label,
        doors=wine_cellar_doors,
        corners=wine_cellar_corners),
];

// the Amethyst Cavity (Joseph, PR 37), below the basement: the buried tower comes down into its
// lower-left corner, the face-staircase inside it.  The ceiling drops low beside the tower (the
// cover in the golem fights) and rises again in the upper right, high enough for the tallest
// golem, which stands there.  No doors: the only way in is the stairs.
amethyst_cavity_corners = path(buried_tower_corners[0], [[4,0], [4,4], [0,4], [-4,0], [0,-3], [-1,-1], [-3,0]]);
amethyst_cavity_label = ["31", amethyst_cavity_corners[2] + [-2,2]];

cavity = [
    room_data(
        name="amethyst cavity",
        label_=amethyst_cavity_label,
        corners=amethyst_cavity_corners),
];


// ---------------- Chimney hearths, from the antiquity file ---------------
// Cells are written from the corners of the room they stand in, so they
// follow if you move a room.  Stairs, privies and wall rings are empty here:
// the present-day stairs are rooms of their own.
bs_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [buried_ruins_corners[3] + [-1,-1], 90, true, 0.5]   // buried ruins
];
f1_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [first_floor_hall_corners[0], -90, false, 0.5],   // first floor hall
    [kitchen_corners[1] + [-1,1], 90, false, 0.5],   // kitchen
    [dining_room_corners[0] + [0.9,0], 0, false, 1],   // dining room
    [southeast_sitting_room_corners[1] + [-1,0], 90, false, 0.5],   // southeast sitting room
    [ballroom_corners[0] + [0,3], -90, false, 0.5],   // ballroom
    [foyer_corners[0] + [0,1], -90, false, 0.5],   // foyer
    [west_sitting_room_corners[3] + [0,-1], -90, false, 0.5],   // west sitting room
    [music_room_corners[3] + [1,-1], 180, false, 0.5],   // music room
    [gallery_corners[2], 90, false, 0.5],   // gallery
    [parlor_corners[1] + [-1,0], 90, false, 0.5],   // parlor
    [conservatory_corners[1] + [-1,1], 90, false, 0.5],   // conservatory
    [northeast_sitting_room_corners[2] + [-1,-1], 180, false, 0.5]   // northeast sitting room: hearth on stack 1, on the face beside the southeast sitting room's
];
f2_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [stair_guest_bedroom_corners[0] + [1,0], 90, false, 0.5],   // stair guest bedroom
    [master_bath_corners[3] + [0,-1], 90, false, 0.5],   // master bathroom
    [west_guest_bedroom_corners[2] + [-2,-1], 180, false, 0.5],   // west guest bedroom
    [morning_room_corners[0] + [2,0], 0, false, 0.5],   // morning room
    [master_bedroom_corners[0] + [0,1], -90, false, 0.5],   // master bedroom
    [office_corners[0] + [2,0], 0, false, 0.5],   // office
    [small_guest_room_corners[0] + [-1,-1], 90, false, 0.5],   // small guest room
    [west_guest_bedroom_corners[3] + [0,-1], -90, true, 0.5],   // west guest bedroom
    [east_guest_bedroom_corners[2] + [-1,1], 180, false, 0.5]   // east guest bedroom
];
f3_stacks = [   // [cell, hearth faces (degrees, 0 = south), flue_only, depth in squares]
    [victros_bedroom_corners[1] + [0,-1], 180, false, 0.5],   // victro's bedroom
    [childrens_bedroom_corners[4] + [2,0], 0, true, 0.5],   // children's bedroom: plain flue breast for stack 5
    [family_room_corners[7] + [0,1], 180, false, 0.5],   // family room
    [nursery_corners[1] + [0,-1], -90, false, 0.5],   // nursery
    [agathas_bedroom_corners[2], 0, false, 0.5],   // agatha's bedroom
    [childrens_bedroom_corners[1] + [0,-1], 90, false, 0.5]   // children's bedroom: hearth on stack 6, straight up from the kitchen
];
f1_stairs = [];
f1_garderobes = [];
f1_wall_rings = [];
f2_stairs = [];
f2_garderobes = [];
f2_wall_rings = [];
f3_stairs = [];
f3_garderobes = [];
f3_wall_rings = [];
bs_stairs = [];
bs_garderobes = [];
bs_wall_rings = [];
at_stairs = [];
at_garderobes = [];
at_wall_rings = [];
bs_windows = [];
f1_windows = [
    ["V", 1, 12.08, 12.92, "glass"],
    ["V", 1, 13.08, 13.92, "glass"],
    ["A", 2, 14, 1, 94.584, 130.416, "glass"],
    ["A", 2, 14, 1, 139.584, 175.416, "glass"],
    ["H", 15, 2.08, 2.92, "glass"],
    ["H", 15, 3.08, 3.92, "glass"],
    ["H", 15, 4.08, 4.92, "glass"],
    ["H", 15, 10.875, 11.125, "slit"],
    ["H", 2, 0.875, 1.125, "slit"],
    ["V", -1, 3.875, 4.125, "slit"]
];
f2_windows = [
    ["H", 4, 6.2, 7.8, "stained"],
    ["V", 1, 7.375, 7.625, "slit"],
    ["A", 2, 14, 1, 127.838, 142.162, "slit"],
    ["V", 1, 11.375, 11.625, "slit"],
    ["H", 16, 6.875, 7.125, "slit"],
    ["H", 15, 10.375, 10.625, "slit"],
    ["H", 2, -0.125, 0.125, "slit"],
    ["V", -1, 2.875, 3.125, "slit"]
];
f3_windows = [
    ["V", 13, 9.375, 9.625, "slit"],
    ["H", 14, 6.875, 7.125, "slit"],
    ["V", 3, 11.375, 11.625, "slit"],
    ["V", 3, 8.375, 8.625, "slit"],
    ["H", 6, 5.875, 6.125, "slit"],
    ["H", 4, 9.375, 9.625, "slit"],
    ["H", 2, 1.875, 2.125, "slit"],
    ["V", -1, 4.875, 5.125, "slit"],
    ["V", 3, 2.875, 3.125, "slit"]
];
at_windows = [
    ["H", 2, 0.875, 1.125, "slit"],
    ["H", 6, 0.875, 1.125, "slit"],
    ["V", 3, 3.875, 4.125, "slit"],
    ["V", -1, 3.875, 4.125, "slit"]
];
at_stacks = [   // chimney piers on the roof sheet
    [agathas_bedroom_corners[2] + [0,-0.5], 0, false, 0.5],   // above agatha's bedroom
    [widows_walk_corners[3] + [0.5,0.5], 0, false, 0.5],   // widow's walk
    [childrens_bedroom_corners[6] + [-0.75,0], 0, false, 0.5],   // above children's bedroom
    [childrens_bedroom_corners[4] + [2,-0.5], 0, false, 0.5],   // above children's bedroom
    [nursery_corners[1] + [-0.25,-1], 0, false, 0.5],   // above nursery
    [small_guest_room_corners[0] + [-0.75,-1], 0, false, 0.5]   // above the small guest room
];

// Furniture that matters in a fight: [name, lower-left, upper-right] in squares, drawn as a dark bar; it blocks sight and movement.
// Joseph, 2026-12-13: a large decorative screen across most of the morning room, just below the master bedroom door;
// it hides Mara's breakfast table from the hall door until it's knocked over. The gap at the far end is a guess.
f2_furniture = [["screen", morning_room_corners[0] + [1,2.8], morning_room_corners[0] + [4,3]]];

// ---------------- Scene ------------------------------
FLAT=true;
flat = !is_undef(FLAT) && FLAT;

// flat (2D) plan colours, the same on every floor
plan_wall_color = "#333333";
plan_grid_color = "lightgray";

module show_floor(rooms, stacks, stairs, garderobes, rings, wall_color, floor_color, grid_color, roof=false, title="", windows=[])
{
    build(grid_w, grid_h, rooms, wall_color=flat ? plan_wall_color : wall_color, floor_color=floor_color, grid_color=flat ? plan_grid_color : grid_color, threedee=!flat, windows=windows);
    floor_features(rooms, stacks, stairs, garderobes, rings, roof=roof, wall_color=flat ? plan_wall_color : wall_color, threedee=!flat);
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
        color("black") translate([lx + 11, ly + 5.5]) text("window (door = plain gap)", size = 4);
        if (len([for (w = windows) if (wtype(w) == "stained") 1]) > 0) {
            color("darkorchid") translate([lx, ly + 1]) square([8, 2]);
            color("black") translate([lx + 11, ly]) text("stained glass", size = 4);
        }
    }
}

module show(which)
{
    if (which == "cavity")
        show_floor(cavity, [], [], [], [], "purple", "white", "purple", title="AMETHYST CAVITY");
    else if (which == "basement")
        show_floor(basement, bs_stacks, bs_stairs, bs_garderobes, bs_wall_rings, "dimgray", "white", "dimgray", windows=bs_windows, title="BASEMENT");
    else if (which == "first")
        show_floor(first_floor, f1_stacks, f1_stairs, f1_garderobes, f1_wall_rings, "blue", "white", "blue", windows=f1_windows, title="FIRST FLOOR");
    else if (which == "second")
        { show_floor(second_floor, f2_stacks, f2_stairs, f2_garderobes, f2_wall_rings, "green", "white", "green", windows=f2_windows, title="SECOND FLOOR");
          color("saddlebrown") for (b = f2_furniture) let(d = real_point(b[2]) - real_point(b[1])) translate(real_point(b[1])) cube([d[0], d[1], flat ? 0.01 : 25]); }
    else if (which == "third")
        show_floor(third_floor, f3_stacks, f3_stairs, f3_garderobes, f3_wall_rings, "yellow", "white", "yellow", windows=f3_windows, title="THIRD FLOOR");
    else if (which == "attic")
        show_floor(attic, at_stacks, at_stairs, at_garderobes, at_wall_rings, "red", "white", "red", roof=true, windows=at_windows, title="ATTIC AND ROOF");
}

pitch_x = 600;
pitch_y = 560;
if (is_undef(FLOOR)) {
    show("first");
    translate([pitch_x, 0, 0]) show("second");
    translate([0, pitch_y, 0]) show("third");
    translate([pitch_x, pitch_y, 0]) show("attic");
    translate([2 * pitch_x, 0, 0]) show("basement");
    translate([2 * pitch_x, pitch_y, 0]) show("cavity");
} else {
    show(FLOOR);
}
