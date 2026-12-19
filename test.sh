#!/bin/sh
# End-to-end checks in a throwaway repo: install, then each kind of edit must show in `git diff`.
set -e
B="${BLENDER:-blender}"; export BLENDER="$B"
HERE="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"; cd "$T"
git init -q
python "$HERE/blend_textconv.py" --install >/dev/null
"$B" -b --factory-startup --python-expr "import bpy;bpy.ops.wm.save_as_mainfile(filepath='a.blend')" >/dev/null 2>&1
git add . && git -c user.name=t -c user.email=t@t commit -qm init

edit() { "$B" -b a.blend --python-expr "import bpy;$1;bpy.ops.wm.save_mainfile()" >/dev/null 2>&1; }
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
expect "light changed" '^\+  light .*energy=50'
edit "o=bpy.data.objects['Cube'];o.rotation_mode='QUATERNION';o.rotation_quaternion=(0.7071,0,0,0.7071)"
expect "quaternion rotation" '^\+  loc=.* quat=\[0.7071, 0.0, 0.0, 0.7071\]'
edit "bpy.data.objects['Cube'].name='Würfel_立方体'"
expect "unicode names" '^\+object Würfel_立方体 type=MESH'
edit "bpy.ops.object.armature_add()"
expect "armature added" '^\+  bone Bone parent=- head='
edit "bpy.data.scenes.new('Shot2')"
expect "second scene" '^\+scene Shot2 '
edit "g=bpy.data.node_groups.new('Scatter','GeometryNodeTree');m=bpy.data.objects['Cube'].modifiers.new('GN','NODES');m.node_group=g"
expect "geometry nodes" '^\+  modifier GN:NODES .*node_group=Scatter'
edit "d=bpy.data.objects['Cube'].driver_add('location',2).driver;d.expression='frame/10'"
expect "driver added" "^\\+  driver location\\[2\\] SCRIPTED expr='frame/10'"
edit "o=bpy.data.objects['Cube'];o.modifiers.new('P','PARTICLE_SYSTEM');o.particle_systems[0].settings.count=77"
expect "particles added" '^\+particle_settings .*count=77'
edit "(bpy.ops.object.grease_pencil_add if bpy.app.version >= (4,3,0) else bpy.ops.object.gpencil_add)(type='MONKEY')"
expect "grease pencil added" '^\+  layer .* strokes='
edit "bpy.data.meshes['Cube'].vertices[0].co.z=5"
expect "mesh bounds" '^\+  bounds min=.* max=\[1.0, 1.0, 5.0\]'

# Huge scene: 1M-vertex mesh plus 2000 objects must still dump in reasonable time.
edit "bpy.ops.mesh.primitive_grid_add(x_subdivisions=1000,y_subdivisions=1000);[bpy.context.scene.collection.objects.link(bpy.data.objects.new(f'E{i}',None)) for i in range(2000)]"
start=$(date +%s); python "$HERE/blend_textconv.py" a.blend > big.txt; secs=$(( $(date +%s) - start ))
grep -q '^mesh Grid verts=1002001 ' big.txt && [ "$secs" -lt 60 ] && echo "PASS huge scene (${secs}s, $(wc -l < big.txt) lines)" || { echo "FAIL huge scene (${secs}s)"; exit 1; }
git checkout -q a.blend

# A file Blender can't open must fail with a clear message, not hang or print garbage.
echo "not a blend" > bad.blend
if python "$HERE/blend_textconv.py" bad.blend >/dev/null 2>err.txt; then echo "FAIL bad file accepted"; exit 1; fi
grep -q "could not read" err.txt && echo "PASS bad file gives a clear error"
# PR summary (what the GitHub Action posts): branch off, change the file, summarise vs main.
MAIN=$(git branch --show-current); git checkout -q -b feature
edit "bpy.data.objects['Cube'].scale=(2,2,2)"
git -c user.name=t -c user.email=t@t commit -qam grow
sh "$HERE/pr-summary.sh" "$MAIN" > summary.md
grep -q '^### `a.blend`' summary.md && grep -q '^+  loc=.*scale=\[2.0, 2.0, 2.0\]' summary.md \
  && echo "PASS PR summary" || { echo "FAIL PR summary"; cat summary.md; exit 1; }
# ...and a file that can't be converted must fail the summary loudly, not pass silently.
git checkout -q a.blend
if GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=diff.blend.textconv GIT_CONFIG_VALUE_0="BLENDER=no-such-blender python $HERE/blend_textconv.py" \
   GIT_CONFIG_KEY_1=diff.blend.cachetextconv GIT_CONFIG_VALUE_1=false sh "$HERE/pr-summary.sh" "$MAIN" > bad-summary.md 2>/dev/null; then echo "FAIL summary hid an error"; exit 1; fi
grep -q 'Could not convert' bad-summary.md && echo "PASS PR summary reports failures"

# Git LFS: committed versions must be converted from the real file, not the LFS pointer.
if git lfs version >/dev/null 2>&1; then
  L="$(mktemp -d)"; cd "$L"; git init -q; git lfs install --local >/dev/null; git lfs track '*.blend' >/dev/null
  python "$HERE/blend_textconv.py" --install >/dev/null
  cp "$T/a.blend" a.blend; git add . && git -c user.name=t -c user.email=t@t commit -qm a
  edit "bpy.data.objects['Cube'].location.x=7"; git -c user.name=t -c user.email=t@t commit -qam b
  git show HEAD | grep -q '^+  loc=\[7.0' && echo "PASS git LFS" || { echo "FAIL git LFS"; git show HEAD; exit 1; }
else
  echo "SKIP git LFS (not installed)"
fi
# --global install must land where git itself looks (HOME / XDG_CONFIG_HOME), never elsewhere.
H="$(mktemp -d)"; G="$(mktemp -d)"
HOME="$H" python "$HERE/blend_textconv.py" --install --global >/dev/null
cd "$G" && git init -q
HOME="$H" git config --global diff.blend.textconv >/dev/null \
  && HOME="$H" git check-attr diff x.blend | grep -q 'diff: blend' \
  && echo "PASS global install" || { echo "FAIL global install"; HOME="$H" git check-attr diff x.blend; exit 1; }
echo "all passed"
