# Changelog

## 1.0.1 — 2026-12-19

- GitHub Marketplace listing: unique action name ("Blender .blend Diff"), description and branding.

## 1.0.0 — 2026-12-19

First release.

- Readable text for scenes, objects, meshes (geometry/UV fingerprints, bounds, shape keys),
  modifiers, constraints, lights, cameras, custom properties, drivers, particles, armatures,
  materials, worlds, node groups, actions, grease pencil (legacy and v3), images,
  collections and linked libraries.
- Output is sorted and rounded, so re-saving an unchanged file gives an empty diff.
- `--install` / `--install --global` for one-step git setup.
- GitHub Action and `pr-summary.sh` for readable `.blend` changes in pull requests.
- Each section is read on its own, so a failure in one part never hides the rest.
- Action downloads the newest Blender by default, prints the summary to the log too, and
  fails the check if a file can't be read.
- Clear hint when a file was saved by a newer Blender than the one installed.
- Tested on Blender 2.93, 3.6, 4.2 and 5.2 (Windows) and 2.93, 3.6, 4.2 and 5.0 (Linux CI).
