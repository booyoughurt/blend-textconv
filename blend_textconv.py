#!/usr/bin/env python3
"""blend-textconv: readable `git diff` for Blender .blend files.

  python blend_textconv.py scene.blend        print the scene as stable text
  python blend_textconv.py --install          set up git in the current repo
  python blend_textconv.py --install --global set up git for every repo

Env BLENDER overrides the Blender executable (default: `blender` on PATH).
"""
import hashlib, os, shutil, subprocess, sys

MARK = "@@BTC "  # every dump line is prefixed so Blender's own log lines can be dropped


def dump():
    import bpy
    out = []
    emit = out.append
    r = lambda v, n=4: [round(x, n) + 0.0 for x in v]  # +0.0 turns -0.0 into 0.0
    by_name = lambda coll: sorted(coll, key=lambda d: d.name)

    def value(v):
        if hasattr(v, "__len__") and not isinstance(v, str):
            return r(v, 3)
        return round(v, 3) + 0.0 if isinstance(v, float) else v

    def settings(block):
        # Simple RNA properties that differ from their defaults: modifier, light, camera settings.
        out = []
        for p in block.bl_rna.properties:
            if p.is_readonly or p.identifier in ("name", "show_expanded") or p.type not in (
                    "BOOLEAN", "INT", "FLOAT", "ENUM", "STRING") or getattr(p, "is_array", False):
                continue
            if p.type == "ENUM" and p.is_enum_flag:
                continue
            v = getattr(block, p.identifier)
            if value(v) != value(p.default):
                out.append(f"{p.identifier}={value(v)}")
        return " ".join(out)

    s = bpy.context.scene
    emit(f"scene {s.name} engine={s.render.engine} frames={s.frame_start}-{s.frame_end} "
         f"fps={s.render.fps} res={s.render.resolution_x}x{s.render.resolution_y} "
         f"units={s.unit_settings.system}/{s.unit_settings.scale_length}")
    if s.camera:
        emit(f"  camera={s.camera.name}")

    for o in by_name(bpy.data.objects):
        emit(f"object {o.name} type={o.type} parent={o.parent.name if o.parent else '-'}"
             + (" hidden" if o.hide_render else ""))
        emit(f"  loc={r(o.location)} rot={r(o.rotation_euler)} scale={r(o.scale)}")
        if o.type == "MESH":
            emit(f"  mesh={o.data.name} dims={r(o.dimensions, 3)}")
        for m in o.modifiers:
            emit(f"  modifier {m.name}:{m.type} {settings(m)}".rstrip())
        if o.type in ("LIGHT", "CAMERA"):
            d = o.data
            extra = f" color={r(d.color, 3)}" if o.type == "LIGHT" else ""
            emit(f"  {o.type.lower()}={d.name}{extra} {settings(d)}".rstrip())
        for k in sorted(o.keys()):
            if not k.startswith("_"):
                emit(f"  prop {k}={value(o[k]) if isinstance(o[k], (int, float, str)) else repr(o[k])}")
        for c in o.constraints:
            emit(f"  constraint {c.name}:{c.type}")
        mats = [sl.material.name if sl.material else "-" for sl in o.material_slots]
        if mats:
            emit("  materials=" + ", ".join(mats))
        if o.animation_data and o.animation_data.action:
            emit(f"  action={o.animation_data.action.name}")

    for me in by_name(bpy.data.meshes):
        # Fingerprint of rounded vertex positions + face indices: any real geometry edit changes it.
        h = hashlib.sha1()
        for v in me.vertices:
            h.update(repr(r(v.co)).encode())
        for p in me.polygons:
            h.update(repr(tuple(p.vertices)).encode())
        emit(f"mesh {me.name} verts={len(me.vertices)} edges={len(me.edges)} "
             f"faces={len(me.polygons)} uv_layers={len(me.uv_layers)} geometry={h.hexdigest()[:12]}")

    for m in by_name(bpy.data.materials):
        emit(f"material {m.name} users={m.users}")
        if m.node_tree:
            for n in sorted(m.node_tree.nodes, key=lambda n: n.name):
                emit(f"  node {n.name}:{n.bl_idname}")
                for i in n.inputs:
                    if not i.is_linked and hasattr(i, "default_value"):
                        emit(f"    {i.identifier}={value(i.default_value)}")
            for l in sorted(m.node_tree.links, key=lambda l: (l.to_node.name, l.to_socket.identifier)):
                emit(f"  link {l.from_node.name}.{l.from_socket.identifier} -> "
                     f"{l.to_node.name}.{l.to_socket.identifier}")

    for a in by_name(bpy.data.actions):
        fr = a.frame_range
        emit(f"action {a.name} frames={round(fr[0], 2)}-{round(fr[1], 2)} users={a.users}")
        for fc in sorted(fcurves(a), key=lambda f: (f.data_path, f.array_index)):
            keys = [(round(k.co[0], 2), round(k.co[1], 3) + 0.0) for k in fc.keyframe_points]
            emit(f"  {fc.data_path}[{fc.array_index}] keys={keys}")

    for i in by_name(i for i in bpy.data.images if i.type != "RENDER_RESULT"):
        emit(f"image {i.name} path={i.filepath} size={list(i.size)}"
             + (" packed" if i.packed_file else ""))
    for c in by_name(bpy.data.collections):
        emit(f"collection {c.name} objects={sorted(o.name for o in c.objects)}"
             + (f" children={sorted(ch.name for ch in c.children)}" if c.children else ""))
    for lib in by_name(bpy.data.libraries):
        emit(f"library {lib.name} path={lib.filepath}")

    sys.stdout.write("".join(MARK + line + "\n" for line in out))
    sys.stdout.flush()


def fcurves(action):
    # Blender 4.4+ keeps curves in layers/strips/channelbags; older versions in action.fcurves.
    if getattr(action, "layers", None):
        return [fc for layer in action.layers for strip in layer.strips
                for bag in getattr(strip, "channelbags", []) for fc in bag.fcurves]
    return list(getattr(action, "fcurves", []))


def git(*args):
    subprocess.run(["git", *args], check=True)


def install(global_):
    blender = os.environ.get("BLENDER") or shutil.which("blender")
    if not blender:
        sys.exit("Blender not found: put it on PATH or set BLENDER=/path/to/blender first.")
    cmd = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
    if os.environ.get("BLENDER"):
        cmd = f'BLENDER="{blender}" {cmd}'  # git runs textconv through sh, also on Windows
    scope = ["--global"] if global_ else []
    git("config", *scope, "diff.blend.textconv", cmd)
    git("config", *scope, "diff.blend.cachetextconv", "true")
    git("config", *scope, "diff.blend.binary", "true")
    if global_:
        path = os.path.expanduser("~/.config/git/attributes")
        os.makedirs(os.path.dirname(path), exist_ok=True)
    else:
        path = ".gitattributes"
    line = "*.blend diff=blend"
    existing = open(path).read() if os.path.exists(path) else ""
    if line not in existing.splitlines():
        with open(path, "a") as f:
            f.write(("\n" if existing and not existing.endswith("\n") else "") + line + "\n")
    print(f"Installed. textconv = {cmd}\nAttributes in {path}. Try: git log -p -- '*.blend'")


def run(path):
    p = subprocess.run([os.environ.get("BLENDER", "blender"), "-b", "--factory-startup", path,
                        "--python", os.path.abspath(__file__), "--"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l[len(MARK):] for l in p.stdout.splitlines(True) if l.startswith(MARK)]
    if p.returncode or not lines:
        sys.exit(f"blend-textconv: Blender could not read {path}\n{p.stderr[-2000:]}")
    sys.stdout.write("".join(lines))


if __name__ == "__main__":
    if "bpy" in sys.modules:
        dump()
    elif sys.argv[1:2] == ["--install"]:
        install("--global" in sys.argv)
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        run(sys.argv[1])
    else:
        sys.exit(__doc__)
