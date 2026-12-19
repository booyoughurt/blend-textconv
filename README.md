# blend-textconv

See what actually changed in a `.blend` file, right in `git diff`, `git log -p` and GitHub Desktop-style tools.

Git treats `.blend` files as opaque binaries: `Binary files differ`. This is a one-file
[textconv driver](https://git-scm.com/docs/gitattributes#_performing_text_diffs_of_binary_files)
that runs Blender headless and prints a stable, sorted summary of the scene, so diffs read like:

```diff
 object ExamTable type=MESH parent=-
-  loc=[0.0, 0.0, 1.525] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
+  loc=[0.0, 0.0, 2.0] rot=[0.0, 0.0, 0.0] scale=[1.0, 1.0, 1.0]
```

It covers objects (type, parent, transform, modifiers, mesh vert/face counts, materials),
materials, images, and collections. Output is sorted by name and rounded, so saving
without changes produces no diff.

## Setup

Needs Python 3 and Blender (tested with 5.2) on the machine running git.

```sh
git config --global diff.blend.textconv "python /path/to/blend_textconv.py"
echo '*.blend diff=blend' >> .gitattributes
```

If `blender` is not on PATH, set `BLENDER=/path/to/blender`. For speed on big
histories, add `git config --global diff.blend.cachetextconv true`.

Try it alone: `python blend_textconv.py scene.blend`.

## Test

```sh
BLENDER=/path/to/blender sh test.sh
```

## Limits

Summaries, not full data: a vertex nudged inside a mesh shows only if counts change,
and node edits show only as a node-count change. Each diff side costs one headless Blender launch (about 1–2 s).

MIT licensed.
