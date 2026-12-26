#!/bin/bash
# One high-resolution top-down PNG per floor, for both houses, into ./plans/
# Usage: ./make_pngs.sh [image-size]     (default 4000, square)
SCAD=${SCAD:-/Applications/OpenSCAD-2021.01.app/Contents/MacOS/OpenSCAD}   # override: SCAD=openscad ./make_pngs.sh
SIZE=${1:-4000}
mkdir -p plans
render() {   # file prefix floor...
    file=$1; prefix=$2; shift 2
    for floor in "$@"; do
        echo "$prefix $floor"
        $SCAD -D FLAT=true -D "FLOOR=\"$floor\"" \
            --projection=o --camera=0,0,0,0,0,0,1 --autocenter --viewall \
            --imgsize=$SIZE,$SIZE -o plans/${prefix}_${floor}.png "$file" 2>&1 | tail -2
    done
}
render echo_house_antiquity_layout.scad antiquity basement first second third roofs
render echo_house_present_layout.scad present cavity basement first second third attic
