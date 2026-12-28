#!/bin/bash
# Build and route the board in a work folder. Usage: scripts/build_pcb.sh WORKDIR [finish]
set -e; cd "$(dirname "$0")/.."; W=$1; STEP=${2:-all}; K=/mnt/kicad10/kicad10; T=$HOME/DonTrainSign/tools; mkdir -p "$W"
if [ $STEP = all ]; then
$K kicad-cli sch export netlist -o "$W/n.net" NixieESP32Ctrl.kicad_sch >/dev/null
$K python3.11 scripts/make_pcb.py place "$W/b.kicad_pcb" "$W/n.net" "$W/b.dsn"
cp sym-lib-table fp-lib-table "$W/"; ln -sfn "$PWD/lib" "$W/lib"; cp NixieESP32Ctrl.kicad_sch "$W/b.kicad_sch"
$K kicad-cli pcb drc --schematic-parity -o "$W/place.rpt" "$W/b.kicad_pcb" >/dev/null || true
grep -oE "^\[[a-z_]+\]" "$W/place.rpt" | sort | uniq -c
J=$HOME/.var/app/org.kicad.KiCad/data/kicad/7.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/freerouting-1.9.0.jar
( cd "$W"; rm -f b.ses; timeout 240 "$T/java17/bin/java" -jar "$J" -de b.dsn -do b.ses -mp 20 -mt 1 -oit 100 > fr.log 2>&1 || true ); tail -2 "$W/fr.log" | cut -c1-200
cp "$W/b.kicad_pcb" "$W/placed.kicad_pcb"; cp "$W/b.kicad_pro" "$W/placed.kicad_pro"
fi   # "finish" redoes only what follows
cp "$W/placed.kicad_pcb" "$W/b.kicad_pcb"; cp "$W/placed.kicad_pro" "$W/b.kicad_pro"
$K python3.11 scripts/make_pcb.py finish "$W/b.kicad_pcb" "$W/b.ses"
$K kicad-cli pcb drc --schematic-parity --severity-all -o "$W/final.rpt" "$W/b.kicad_pcb" >/dev/null || true
grep -oE "^\[[a-z_]+\]" "$W/final.rpt" | sort | uniq -c
