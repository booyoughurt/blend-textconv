#!/usr/bin/env python3
"""blend-textconv: git textconv driver that turns a .blend file into stable, diffable text.

Usage as driver:  git config diff.blend.textconv "python /path/blend_textconv.py"
                  echo '*.blend diff=blend' >> .gitattributes
Run directly:     python blend_textconv.py scene.blend
Env BLENDER overrides the Blender executable (default: `blender` on PATH).
"""
import os, subprocess, sys

def dump():
    import bpy
    r = lambda v: [round(x, 4) for x in v]
    out = []
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        out.append(f"object {o.name} type={o.type} parent={o.parent.name if o.parent else '-'}")
        out.append(f"  loc={r(o.location)} rot={r(o.rotation_euler)} scale={r(o.scale)}")
        if o.modifiers:
            out.append("  modifiers=" + ", ".join(f"{m.name}:{m.type}" for m in o.modifiers))
        if o.type == "MESH":
            me = o.data
            out.append(f"  mesh={me.name} verts={len(me.vertices)} faces={len(me.polygons)}")
        mats = [s.material.name for s in o.material_slots if s.material]
        if mats:
            out.append("  materials=" + ", ".join(mats))
    for m in sorted(bpy.data.materials, key=lambda m: m.name):
        nodes = sorted(n.bl_idname for n in m.node_tree.nodes) if m.node_tree else []
        out.append(f"material {m.name} users={m.users} nodes={len(nodes)}")
    for i in sorted((i for i in bpy.data.images if i.type != "RENDER_RESULT"), key=lambda i: i.name):
        out.append(f"image {i.name} path={i.filepath} size={list(i.size)}")
    for c in sorted(bpy.data.collections, key=lambda c: c.name):
        out.append(f"collection {c.name} objects={sorted(o.name for o in c.objects)}")
    sys.stdout.write("\n".join(out) + "\n")

if __name__ == "__main__":
    if "bpy" in sys.modules or "--" in sys.argv:
        dump()
    else:
        if len(sys.argv) != 2:
            sys.exit("usage: blend_textconv.py FILE.blend")
        p = subprocess.run([os.environ.get("BLENDER", "blender"), "-b", "--factory-startup",
                            sys.argv[1], "--python", os.path.abspath(__file__), "--"],
                           capture_output=True, text=True)
        if p.returncode:
            sys.exit(p.stderr or "blender failed")
        # Blender prints banners; keep only our lines
        keep = ("object ", "  ", "material ", "image ", "collection ")
        sys.stdout.write("".join(l for l in p.stdout.splitlines(True) if l.startswith(keep)))
