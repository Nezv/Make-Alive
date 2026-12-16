B="$LOCALAPPDATA/Programs/blender-5.3.0-windows-x64/blender.exe"
python shape.py || exit 1
"$B" -b --factory-startup --python-exit-code 1 --python cut.py 2>&1 | grep -E "^iters|Error|Trace|File"
"$B" -b --factory-startup --python render.py -- ${1:-body0.npz} "$PWD/r" front,side,back,quarter $2 2>&1 | grep -E "Error|Trace"
python "../../tools/pics.py" sheet r_sheet.png r_front.png r_side.png r_back.png r_quarter.png >/dev/null
