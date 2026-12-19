#!/bin/sh
# End-to-end checks in a throwaway repo: install, then each kind of edit must show in `git diff`.
set -e
B="${BLENDER:-blender}"; export BLENDER="$B"
HERE="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"; cd "$T"
git init -q
python "$HERE/blend_textconv.py" --install >/dev/null
"$B" -b --factory-startup --python-expr "import bpy;bpy.ops.wm.save_as_mainfile(filepath='a.blend')" >/dev/null
git add . && git -c user.name=t -c user.email=t@t commit -qm init

edit() { "$B" -b a.blend --python-expr "import bpy;$1;bpy.ops.wm.save_mainfile()" >/dev/null; }
expect() {  # $1 label, $2 regex that must appear in the diff
  if git diff | grep -qE "$2"; then echo "PASS $1"; else echo "FAIL $1"; git diff; exit 1; fi
  git checkout -q a.blend
}

edit "pass"  # re-save with no changes: bytes differ, text must not
[ -z "$(git diff)" ] && echo "PASS re-save gives no diff" || { echo "FAIL re-save"; git diff; exit 1; }
edit "bpy.data.objects['Cube'].location.z=3"
expect "object moved" '^\+  loc=\[0.0, 0.0, 3.0\]'
edit "bpy.data.meshes['Cube'].vertices[0].co.x+=0.5"
expect "vertex edited" '^\+mesh Cube .*geometry='
edit "m=bpy.data.materials['Material'];m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=0.1"
expect "material changed" '^\+    Roughness=0.1'
edit "o=bpy.data.objects['Cube'];o.keyframe_insert('location',frame=1);o.location.x=4;o.keyframe_insert('location',frame=40)"
expect "animation added" '^\+  location\[0\] keys=\[\(1.0, 0.0\), \(40.0, 4.0\)\]'
edit "bpy.data.objects.remove(bpy.data.objects['Light'])"
expect "object deleted" '^-object Light type=LIGHT'
edit "m=bpy.data.objects['Cube'].modifiers.new('Sub','SUBSURF');m.levels=3"
expect "modifier added" '^\+  modifier Sub:SUBSURF .*levels=3'
edit "bpy.data.lights['Light'].energy=50"
expect "light changed" '^\+  light=Light .*energy=50'
echo "all passed"
