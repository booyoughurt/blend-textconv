#!/bin/sh
# End-to-end check: build a .blend, commit, move the cube, expect the move in `git diff`.
set -e
B="${BLENDER:-blender}"; HERE="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"; cd "$T"
git init -q && echo '*.blend diff=blend' > .gitattributes
git config diff.blend.textconv "python $HERE/blend_textconv.py"
"$B" -b --factory-startup --python-expr "import bpy;bpy.ops.wm.save_as_mainfile(filepath='a.blend')" >/dev/null
git add . && git -c user.name=t -c user.email=t@t commit -qm init
"$B" -b a.blend --python-expr "import bpy;bpy.data.objects['Cube'].location.z=3;bpy.ops.wm.save_mainfile()" >/dev/null
git diff | grep -q '^+  loc=\[0.0, 0.0, 3.0\]' && echo PASS || { echo FAIL; git diff; exit 1; }
