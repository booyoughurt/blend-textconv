# blend-textconv

[![test](https://github.com/booyoughurt/blend-textconv/actions/workflows/test.yml/badge.svg)](https://github.com/booyoughurt/blend-textconv/actions/workflows/test.yml)
![Blender 2.80+](https://img.shields.io/badge/Blender-2.80%2B-orange)
![Python 3](https://img.shields.io/badge/Python-3-blue)
[![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**See what changed inside a `.blend` file, right in `git diff`.**

Git can't read Blender files, so every change looks the same:

```
Binary files a/robot.blend and b/robot.blend differ
```

With blend-textconv, the same diff reads like code:

```diff
 object Arm.L type=MESH parent=Torso
-  loc=[0.42, 0.0, 1.1] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
+  loc=[0.42, 0.0, 1.3] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
-  modifier Subdivision:SUBSURF levels=2
+  modifier Subdivision:SUBSURF levels=3
-mesh Arm.L verts=482 edges=960 faces=480 geometry=9b0e1f3c21aa uv=31c0d2a4e7f9
+mesh Arm.L verts=482 edges=960 faces=480 geometry=4d77c09e5b12 uv=31c0d2a4e7f9
 material Metal users=3
   node Principled BSDF:ShaderNodeBsdfPrincipled
-    Roughness=0.4
+    Roughness=0.15
+object Spot type=LIGHT parent=-
```

It's one Python file, with no add-on and nothing to change in how you work.

---

## Quick start

You need **Python 3**, **Blender 2.80 or newer** (official or custom builds) and **git**.

```sh
git clone https://github.com/booyoughurt/blend-textconv
cd my-blender-project
python ../blend-textconv/blend_textconv.py --install
```

That's it. Now `git diff`, `git log -p` and `git show` print readable `.blend` changes.

- Use **`--install --global`** to turn it on for every repo on your machine.
- If `blender` isn't on your PATH, point to it once, before `--install`:

  ```sh
  export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"     # macOS
  export BLENDER="$HOME/blender-4.2/blender"                            # Linux
  ```
  ```powershell
  $env:BLENDER = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"   # Windows
  ```

## Everyday use

```sh
git diff                          # what you changed since the last commit
git log -p -- assets/hero.blend   # the whole history of one asset
git show HEAD~3 -- '*.blend'      # what an old commit did to your scenes
git diff main...my-branch         # review a branch before merging
python blend_textconv.py hero.blend   # just print a scene, no git needed
```

Tools built on git's diff pick it up too, such as VS Code's source control view, lazygit and tig.
Add `--no-textconv` to any git command to see the raw binary diff again.

## What gets compared

| Line | What it tells you |
|---|---|
| `scene` | render engine, frame range, fps, resolution, units, active camera and world |
| `object` | type, parent (including the parent bone), location, rotation in whatever mode the object uses, scale, size, visibility |
| `  modifier` / `  constraint` | the type plus **every setting changed from its default**, such as `levels=3` or `node_group=Scatter` |
| `  light` / `  camera` | color, energy, lens, clipping and any other changed setting |
| `  prop` | custom properties, so game metadata like `health=100` is diffed too |
| `mesh` | vertex, edge and face counts, a **geometry fingerprint** and a **UV fingerprint** (move one vertex and the fingerprint changes), the **bounding box** so you can see roughly where the edit happened, and shape keys |
| `  driver` | every driver's expression and the variables it reads |
| `  particles` / `particle_settings` | particle systems on each object and every changed setting, such as `count=5000` |
| `grease_pencil` / `  layer` | layers, frame counts and a stroke fingerprint. Works with both the old and the new (4.3+) grease pencil. |
| `armature` / `bone` | every bone's parent, head and tail |
| `material` / `world` / `node_group` | every node, its input values, and every link between nodes, for shaders and geometry nodes alike |
| `action` | every animated channel with its keyframes. Long mocap curves are shortened to a count, a range and a fingerprint. |
| `image`, `collection`, `library` | file paths, packed state, which objects sit in which collection, linked files |

Output is sorted and rounded on purpose. If you open and save a file without changing anything,
the diff is empty, even though the bytes on disk changed.

## Pull requests (GitHub Actions)

Add the readable diff of every changed `.blend` file to your PR's checks page:

```yaml
# .github/workflows/blend-diff.yml
on: pull_request
jobs:
  blend-diff:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0, lfs: true }
      - uses: booyoughurt/blend-textconv@v1
```

It downloads the newest Blender by default. To pin one, add
`with: { blender-version: "4.2.23" }`, but it must be at least as new as the Blender that
saved your files. If a file can't be read, the check fails and the summary says why.

The same summary works offline: `sh pr-summary.sh main > summary.md`.

## How it works

1. `--install` sets two git options, `diff.blend.textconv` and `diff.blend.cachetextconv`,
   and adds `*.blend diff=blend` to `.gitattributes`.
2. Whenever git diffs a `.blend` file, it runs `blend_textconv.py` on each version.
3. The script starts Blender in the background with factory settings, so your add-ons can't
   change the output. Blender then runs the same script from inside, and it walks `bpy.data`.
4. Every fact is printed as one tagged line. Blender's own log messages are filtered out.
5. Git diffs the two text versions like normal code. The cache means each version is only
   converted once.

## Built to survive real projects

- **Big scenes.** Meshes are read in bulk, not vertex by vertex. A 1-million-vertex mesh plus
  2,000 objects converts in about 6 s.
- **Any Blender build.** Each part of the scene is read on its own. If a custom or future
  build renames something, that one part prints a `! …` line and everything else still diffs.
- **Linked libraries.** Linked data is labeled with its source file, so two things with the
  same name never get mixed up.
- **Git LFS.** Works with LFS-tracked files, history included.
- **Any language.** Object and material names in any script or language come out as UTF-8 on
  every OS.
- **Bad files.** A corrupt or non-Blender file gives a clear error instead of a hang or garbage.

## Tests

```sh
BLENDER=/path/to/blender sh test.sh
```

This makes a throwaway repo and checks 23 cases: saving with no changes gives no diff; moving
an object, editing a vertex, changing a material, adding keyframes, deleting an object, adding
a modifier, changing a light, quaternion rotation, Unicode names, armatures, multiple scenes and
geometry nodes, drivers, particles, grease pencil and mesh bounds each show up; plus a 1M-vertex scene, a corrupt file, the PR summary (including failing loudly), Git LFS and `--install --global`.
**Tested:** all 23 pass on Blender **2.93.18, 3.6.23, 4.2.23 and 5.2** on Windows, and on **2.93.18, 3.6.23, 4.2.23 and 5.0.0** on Linux in CI for every push.

## Limits

- For meshes it shows the counts, the fingerprint and the bounding box, not a list of every vertex
  that moved. That's on purpose: a full vertex dump would make diffs of real models unreadable.
- Each side of a diff starts Blender once, which takes about 1–2 s. After that it's cached.
- It makes diffs readable. It doesn't merge `.blend` files, so keep using LFS locking for
  shared assets.

## Contributing

Issues and PRs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
