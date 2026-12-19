# blend-textconv

**Readable `git diff` for Blender `.blend` files.** You can see what changed in a scene in
your terminal, your editor and your pull requests, without opening Blender.

```
$ git diff
Binary files a/robot.blend and b/robot.blend differ        ← without blend-textconv
```

```diff
$ git diff                                                    ← with blend-textconv
 object Arm.L type=MESH parent=Torso
-  loc=[0.42, 0.0, 1.1] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
+  loc=[0.42, 0.0, 1.3] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
-  modifier Subdivision:SUBSURF levels=2
+  modifier Subdivision:SUBSURF levels=3
-mesh Arm.L verts=482 edges=960 faces=480 uv_layers=1 geometry=9b0e1f3c21aa
+mesh Arm.L verts=482 edges=960 faces=480 uv_layers=1 geometry=4d77c09e5b12
 material Metal users=3
   node Principled BSDF:ShaderNodeBsdfPrincipled
-    Roughness=0.4
+    Roughness=0.15
+object Spot type=LIGHT parent=-
+  light=Spot color=[1.0, 0.9, 0.8] type=SPOT energy=800.0
```

One Python file. No add-on, no Blender UI, no extra dependencies, and no change to how you save files.

## Why

Artists and indie game devs keep `.blend` files in git, but every review is blind:
*"did this commit just move the camera, or did someone wreck the topology?"* Git can
diff binary files through a **textconv driver**, a program that turns the file into text
before the diff runs. This repo is that driver for Blender.

## What it shows

| Section | Details |
|---|---|
| `scene` | render engine, frame range, fps, resolution, units, active camera |
| `object` | type, parent, location / rotation / scale, dimensions, render visibility, custom properties, constraints, assigned action |
| `modifier` | type plus **every setting changed from its default** (`levels=3`, `count=8`, …) |
| `light` / `camera` | color, energy, size, lens, and any other non-default setting |
| `mesh` | vertex / edge / face / UV counts plus a **geometry fingerprint**, so moving even one vertex shows up |
| `material` | every node, its unlinked input values, and every link between nodes |
| `action` | each animated channel with its keyframes `(frame, value)` |
| `image`, `collection`, `library` | file paths, sizes, packed state, membership, linked libraries |

All output is **sorted by name and rounded**. Saving a file without changing it gives
an empty diff, even though the bytes on disk are different.

## Install

You need Python 3 and Blender on the machine that runs git.

```sh
git clone https://github.com/<you>/blend-textconv
cd your-blender-project
python /path/to/blend-textconv/blend_textconv.py --install           # this repo only
python /path/to/blend-textconv/blend_textconv.py --install --global  # every repo
```

`--install` writes the git config (`diff.blend.textconv`, plus `cachetextconv` so each version
of a file is only converted once) and adds `*.blend diff=blend` to `.gitattributes`, or to your
global attributes file with `--global`.

If `blender` is not on your PATH, set it first:

```sh
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender" python blend_textconv.py --install
```
```powershell
$env:BLENDER = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"; python blend_textconv.py --install
```

<details><summary>Manual setup (no script)</summary>

```sh
git config diff.blend.textconv "python /path/to/blend_textconv.py"
git config diff.blend.cachetextconv true
echo '*.blend diff=blend' >> .gitattributes
```
</details>

## Use

Everything that shows a diff now understands `.blend` files:

```sh
git diff                         # uncommitted changes
git log -p -- assets/hero.blend  # the full history of one asset, readable
git show HEAD~3 -- '*.blend'     # what an old commit did
git diff main...feature          # review a branch
python blend_textconv.py hero.blend | less   # inspect a file with no git involved
```

Tools that use git's diff, such as VS Code, lazygit and `tig`, show the readable version too.
Add `--no-textconv` to any command to get the raw binary diff back.

### In pull requests (GitHub Actions)

Add a readable summary of every changed `.blend` file to the PR's checks page:

```yaml
# .github/workflows/blend-diff.yml
on: pull_request
jobs:
  blend-diff:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0, lfs: true }
      - uses: <you>/blend-textconv@main
        with: { blender-version: "4.2.3" }
```

## How it works

1. Git sees `diff=blend` on a `.blend` path and runs the textconv command on both versions.
2. `blend_textconv.py` launches `blender -b --factory-startup <file> --python blend_textconv.py`.
   Factory startup means your own add-ons and preferences can't change the output.
3. Inside Blender, the same file walks `bpy.data` and prints one prefixed line per fact.
   The outer process keeps only those lines, which drops Blender's own startup messages.
4. Git diffs the two text dumps like normal source code.

## Git LFS

Not tested yet. For committed versions git may hand textconv the small LFS pointer instead of the real file. Then the output is a short error rather than a scene, and the diff of your working copy still works. Reports welcome.

## Test

```sh
BLENDER=/path/to/blender sh test.sh
```

This builds a throwaway repo and checks that each kind of edit shows up in `git diff`:
moving an object, editing a vertex, changing a material, adding keyframes, deleting an
object, adding a modifier and changing a light. It also checks that re-saving an unchanged
file gives no diff. CI runs it on every push.

## Limits

- **A summary, not a full dump.** The geometry fingerprint tells you *that* a mesh changed,
  not which vertices. Grease pencil, geometry-node trees, drivers and particle systems are
  not listed yet. PRs welcome.
- **Speed.** Each side of a diff costs one headless Blender launch, about 1–2 s.
  `cachetextconv` makes repeat runs of `git log -p` instant.
- **Merging.** This makes diffs readable. It does not merge `.blend` files. Keep using
  LFS file locking for shared assets.

## License

MIT
