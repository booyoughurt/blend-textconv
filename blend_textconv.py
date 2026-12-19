#!/usr/bin/env python3
"""blend-textconv: readable `git diff` for Blender .blend files.

Usage:
  python blend_textconv.py FILE.blend          print the scene as stable, diffable text
  python blend_textconv.py --install           enable for the current git repo
  python blend_textconv.py --install --global  enable for every repo on this machine
  python blend_textconv.py --version

Set BLENDER=/path/to/blender if Blender is not on PATH.
Supports Blender 2.80 and newer, official and custom builds.

https://github.com/booyoughurt/blend-textconv  (MIT)
"""
import hashlib
import os
import shutil
import subprocess
import sys

__version__ = "1.0.0"

MARK = "@@BTC "    # prefix on every dump line, so Blender's own log lines can be dropped
MAX_KEYS = 30      # longer keyframe lists are summarised as count + fingerprint


# ---------------------------------------------------------------- inside Blender

def dump():
    import bpy
    out = []
    emit = out.append

    def num(x, n=4):
        return round(x, n) + 0.0  # +0.0 turns -0.0 into 0.0

    def vec(v, n=4):
        return [num(x, n) for x in v]

    def value(v):
        if isinstance(v, float):
            return num(v, 3)
        if hasattr(v, "to_dict"):
            return v.to_dict()
        if hasattr(v, "__len__") and not isinstance(v, str):
            return [value(x) for x in v]
        return v

    def by_name(coll):
        # Linked datablocks can share a name with local ones: library path breaks the tie.
        return sorted(coll, key=lambda d: (d.name, d.library.filepath if getattr(d, "library", None) else ""))

    def label(d):
        return d.name + (f" [{d.library.filepath}]" if getattr(d, "library", None) else "")

    def section(name, fn, *args):
        # One odd datablock or a renamed API in some Blender build must not kill the whole diff.
        try:
            fn(*args)
        except Exception as e:
            emit(f"! {name}: {type(e).__name__}: {e}")

    def settings(block):
        """Simple settings that differ from their defaults (modifiers, lights, cameras)."""
        parts = []
        for p in block.bl_rna.properties:
            try:
                if p.is_readonly or p.identifier in ("name", "show_expanded", "is_active", "active"):
                    continue
                if p.type == "POINTER":
                    ref = getattr(block, p.identifier)
                    if isinstance(ref, bpy.types.ID):
                        parts.append(f"{p.identifier}={ref.name}")
                    continue
                if p.type not in ("BOOLEAN", "INT", "FLOAT", "ENUM", "STRING"):
                    continue
                if getattr(p, "is_array", False) or (p.type == "ENUM" and p.is_enum_flag):
                    continue
                v = value(getattr(block, p.identifier))
                if v != value(p.default):
                    parts.append(f"{p.identifier}={v}")
            except Exception:
                continue
        return " ".join(parts)

    def fingerprint(*arrays):
        h = hashlib.sha1()
        for a in arrays:
            h.update(repr(a).encode())
        return h.hexdigest()[:12]

    def flat(coll, attr, width, cast=float):
        # foreach_get reads a whole mesh in one call: millions of verts in well under a second.
        buf = [cast(0)] * (len(coll) * width)
        if buf:
            coll.foreach_get(attr, buf)
        return buf

    def scenes():
        for s in by_name(bpy.data.scenes):
            emit(f"scene {label(s)} engine={s.render.engine} frames={s.frame_start}-{s.frame_end} "
                 f"fps={s.render.fps} res={s.render.resolution_x}x{s.render.resolution_y}"
                 f"@{s.render.resolution_percentage}% units={s.unit_settings.system}/"
                 f"{num(s.unit_settings.scale_length)}")
            emit(f"  camera={s.camera.name if s.camera else '-'} world={s.world.name if s.world else '-'}")

    def drivers(d, indent="  "):
        ad = getattr(d, "animation_data", None)
        for fc in sorted(ad.drivers if ad else [], key=lambda f: (f.data_path, f.array_index)):
            dr = fc.driver
            vars_ = ", ".join(f"{v.name}<-{t.id.name if t.id else '-'}.{t.data_path or t.bone_target or t.transform_type}"
                              for v in dr.variables for t in v.targets[:1])
            emit(f"{indent}driver {fc.data_path}[{fc.array_index}] {dr.type} expr={dr.expression!r} vars=[{vars_}]")

    def rotation(o):
        if o.rotation_mode == "QUATERNION":
            return f"quat={vec(o.rotation_quaternion)}"
        if o.rotation_mode == "AXIS_ANGLE":
            return f"axis_angle={vec(o.rotation_axis_angle)}"
        return f"rot={vec(o.rotation_euler)}" + ("" if o.rotation_mode == "XYZ" else f" {o.rotation_mode}")

    def obj(o):
        emit(f"object {label(o)} type={o.type} parent={o.parent.name if o.parent else '-'}"
             + (f":{o.parent_bone}" if o.parent_type == "BONE" else "")
             + (" hidden" if o.hide_render else ""))
        emit(f"  loc={vec(o.location)} {rotation(o)} scale={vec(o.scale)}")
        if o.data is not None:
            emit(f"  data={label(o.data)}" + (f" dims={vec(o.dimensions, 3)}" if o.type == "MESH" else ""))
        if o.type in ("LIGHT", "CAMERA"):
            extra = f" color={vec(o.data.color, 3)}" if o.type == "LIGHT" else ""
            emit(f"  {o.type.lower()}{extra} {settings(o.data)}".rstrip())
        if o.instance_type == "COLLECTION" and o.instance_collection:
            emit(f"  instances={o.instance_collection.name}")
        for m in o.modifiers:
            emit(f"  modifier {m.name}:{m.type} {settings(m)}".rstrip())
        for c in o.constraints:
            emit(f"  constraint {c.name}:{c.type} {settings(c)}".rstrip())
        if o.vertex_groups:
            emit(f"  vertex_groups={[g.name for g in o.vertex_groups]}")
        mats = [sl.material.name if sl.material else "-" for sl in o.material_slots]
        if mats:
            emit("  materials=" + ", ".join(mats))
        for k in sorted(o.keys()):
            if not k.startswith("_") and k not in ("cycles", "cycles_visibility"):
                emit(f"  prop {k}={value(o[k])}")
        if o.animation_data and o.animation_data.action:
            emit(f"  action={o.animation_data.action.name}")
        drivers(o)
        for ps in o.particle_systems:
            emit(f"  particles {ps.name} settings={ps.settings.name if ps.settings else '-'} seed={ps.seed}")

    def mesh(me):
        co = [num(x) for x in flat(me.vertices, "co", 3)]
        loops = flat(me.loops, "vertex_index", 1, int)
        sizes = flat(me.polygons, "loop_total", 1, int)
        uv = me.uv_layers.active
        uvs = [num(x) for x in flat(uv.data, "uv", 2)] if uv else []
        emit(f"mesh {label(me)} verts={len(me.vertices)} edges={len(me.edges)} faces={len(me.polygons)} "
             f"geometry={fingerprint(co, loops, sizes)} uv={fingerprint(uvs) if uv else '-'}")
        if co:  # bounds show roughly where a geometry edit happened, which the fingerprint can't
            lo = [num(min(co[i::3]), 3) for i in range(3)]
            hi = [num(max(co[i::3]), 3) for i in range(3)]
            emit(f"  bounds min={lo} max={hi}")
        if me.shape_keys:
            drivers(me.shape_keys)
        keys = me.shape_keys.key_blocks if me.shape_keys else []
        if keys:
            emit(f"  shape_keys={[k.name for k in keys]}")
        if me.materials:
            emit(f"  materials={[m.name if m else '-' for m in me.materials]}")

    def armature(a):
        emit(f"armature {label(a)} bones={len(a.bones)}")
        for b in sorted(a.bones, key=lambda b: b.name):
            emit(f"  bone {b.name} parent={b.parent.name if b.parent else '-'} "
                 f"head={vec(b.head_local, 3)} tail={vec(b.tail_local, 3)}")

    def tree(t, indent="  "):
        for n in sorted(t.nodes, key=lambda n: n.name):
            extra = f" group={n.node_tree.name}" if getattr(n, "node_tree", None) else ""
            emit(f"{indent}node {n.name}:{n.bl_idname}{extra}")
            for i in n.inputs:
                if not i.is_linked and hasattr(i, "default_value"):
                    try:
                        emit(f"{indent}  {i.identifier}={value(i.default_value)}")
                    except Exception:
                        pass
        for l in sorted(t.links, key=lambda l: (l.to_node.name, l.to_socket.identifier,
                                                l.from_node.name, l.from_socket.identifier)):
            emit(f"{indent}link {l.from_node.name}.{l.from_socket.identifier} -> "
                 f"{l.to_node.name}.{l.to_socket.identifier}")

    def shaded(kind, d):
        emit(f"{kind} {label(d)} users={d.users}")
        if getattr(d, "node_tree", None):
            tree(d.node_tree)

    def action(a):
        fr = a.frame_range
        emit(f"action {label(a)} frames={num(fr[0], 2)}-{num(fr[1], 2)} users={a.users}")
        for fc in sorted(fcurves(a), key=lambda f: (f.data_path, f.array_index)):
            keys = [(num(k.co[0], 2), num(k.co[1], 3)) for k in fc.keyframe_points]
            shown = keys if len(keys) <= MAX_KEYS else f"{len(keys)} keys {keys[0]}..{keys[-1]} #{fingerprint(keys)}"
            emit(f"  {fc.data_path}[{fc.array_index}] keys={shown}")

    def particles(p):
        emit(f"particle_settings {label(p)} {settings(p)}".rstrip())

    def pencil(g):
        # Legacy grease pencil (<4.3) has layers->frames->strokes; GPv3 (4.3+) layers->frames->drawing.
        emit(f"grease_pencil {label(g)} layers={len(g.layers)}")
        for layer in sorted(g.layers, key=lambda l: getattr(l, "info", None) or l.name):
            sig = []
            for f in layer.frames:
                strokes = getattr(f, "strokes", None)
                if strokes is not None:
                    sig.append((f.frame_number, [(len(st.points), [vec(pt.co, 3) for pt in st.points]) for st in strokes]))
                else:
                    dw = getattr(f, "drawing", None)
                    pos = []
                    if dw is not None and "position" in dw.attributes:
                        pos = [num(x, 3) for x in flat(dw.attributes["position"].data, "vector", 3)]
                    sig.append((f.frame_number, len(getattr(dw, "strokes", [])) if dw else 0, pos))
            emit(f"  layer {getattr(layer, 'info', None) or layer.name} frames={len(layer.frames)} "
                 f"strokes={fingerprint(sig)}")

    section("scenes", scenes)
    for o in by_name(bpy.data.objects):
        section(f"object {o.name}", obj, o)
    for me in by_name(bpy.data.meshes):
        section(f"mesh {me.name}", mesh, me)
    for a in by_name(bpy.data.armatures):
        section(f"armature {a.name}", armature, a)
    for m in by_name(bpy.data.materials):
        section(f"material {m.name}", shaded, "material", m)
    for w in by_name(bpy.data.worlds):
        section(f"world {w.name}", shaded, "world", w)
    for g in by_name(bpy.data.node_groups):
        section(f"node_group {g.name}", lambda g=g: (emit(f"node_group {label(g)} type={g.bl_idname}"), tree(g)))
    for a in by_name(bpy.data.actions):
        section(f"action {a.name}", action, a)
    for i in by_name(i for i in bpy.data.images if i.type != "RENDER_RESULT"):
        section(f"image {i.name}", lambda i=i: emit(
            f"image {label(i)} path={i.filepath} size={list(i.size)}" + (" packed" if i.packed_file else "")))
    for c in by_name(bpy.data.collections):
        section(f"collection {c.name}", lambda c=c: emit(
            f"collection {label(c)} objects={sorted(o.name for o in c.objects)}"
            + (f" children={sorted(ch.name for ch in c.children)}" if c.children else "")))
    for p in by_name(bpy.data.particles):
        section(f"particles {p.name}", particles, p)
    for coll_name in ("grease_pencils", "grease_pencils_v3"):
        for g in by_name(getattr(bpy.data, coll_name, [])):
            section(f"grease_pencil {g.name}", pencil, g)
    for lib in by_name(bpy.data.libraries):
        emit(f"library {lib.name} path={lib.filepath}")

    sys.stdout.buffer.write("".join(MARK + line + "\n" for line in out).encode("utf-8"))
    sys.stdout.flush()


def fcurves(action):
    # Blender 4.4+ keeps curves in layers/strips/channelbags; older versions in action.fcurves.
    if getattr(action, "layers", None):
        return [fc for layer in action.layers for strip in layer.strips
                for bag in getattr(strip, "channelbags", []) for fc in bag.fcurves]
    return list(getattr(action, "fcurves", []))


# ---------------------------------------------------------------- outside Blender

def git(*args, check=True):
    return subprocess.run(["git", *args], check=check, capture_output=True, text=True).stdout.strip()


def install(global_):
    blender = os.environ.get("BLENDER") or shutil.which("blender")
    if not blender:
        sys.exit("Blender not found: put it on PATH or set BLENDER=/path/to/blender first.")
    # Forward slashes: git runs textconv through sh, also on Windows, where backslashes are escapes.
    fwd = lambda p: p.replace("\\", "/")
    cmd = f'"{fwd(sys.executable)}" "{fwd(os.path.abspath(__file__))}"'
    if os.environ.get("BLENDER"):
        cmd = f'BLENDER="{fwd(blender)}" {cmd}'
    scope = ["--global"] if global_ else []
    git("config", *scope, "diff.blend.textconv", cmd)
    git("config", *scope, "diff.blend.cachetextconv", "true")
    if global_:
        home = os.environ.get("HOME") or os.path.expanduser("~")  # git's idea of home, also on Windows
        path = git("config", "--global", "core.attributesFile", check=False)
        if not path:
            base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
            path = os.path.join(base, "git", "attributes")
        if path.startswith("~"):
            path = home + path[1:]
        os.makedirs(os.path.dirname(path), exist_ok=True)
    else:
        path = os.path.join(git("rev-parse", "--show-toplevel"), ".gitattributes")
    line = "*.blend diff=blend"
    existing = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if line not in existing.splitlines():
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(("\n" if existing and not existing.endswith("\n") else "") + line + "\n")
    print(f"blend-textconv installed.\n  textconv:   {cmd}\n  attributes: {path}\n"
          f"Try: git log -p -- '*.blend'")


def run(path):
    blender = os.environ.get("BLENDER", "blender")
    try:
        p = subprocess.run([blender, "-b", "--factory-startup", path, "--python", os.path.abspath(__file__), "--"],
                           capture_output=True)
    except FileNotFoundError:
        sys.exit(f"blend-textconv: Blender not found at '{blender}'. Set BLENDER=/path/to/blender.")
    text = p.stdout.decode("utf-8", "replace")
    lines = [l[len(MARK):] for l in text.splitlines(True) if l.startswith(MARK)]
    if not lines:
        err = (p.stderr.decode("utf-8", "replace") + text)[-1500:]
        hint = ""
        with open(path, "rb") as f:
            magic = f.read(7)
        # A real .blend (plain, gzip or zstd) that won't open almost always comes from a newer Blender.
        if magic.startswith((b"BLENDER", b"\x1f\x8b", b"\x28\xb5\x2f\xfd")):
            ver = subprocess.run([blender, "--version"], capture_output=True).stdout.decode("utf-8", "replace")
            hint = (f"\nHint: this file may come from a newer Blender than "
                    f"{(ver.splitlines() or ['the one set in BLENDER'])[0].strip()}. Point BLENDER at a newer build.")
        sys.exit(f"blend-textconv: Blender could not read {path}\n{err}{hint}")
    sys.stdout.buffer.write("".join(lines).encode("utf-8"))


if __name__ == "__main__":
    if "bpy" in sys.modules:
        dump()
    elif sys.argv[1:2] == ["--version"]:
        print(f"blend-textconv {__version__}")
    elif sys.argv[1:2] == ["--install"]:
        install("--global" in sys.argv)
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        run(sys.argv[1])
    else:
        sys.exit(__doc__)
