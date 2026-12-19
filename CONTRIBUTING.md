# Contributing

Thanks for helping! Bug reports with a small `.blend` that shows the problem are the most useful.

## Run the tests

```sh
BLENDER=/path/to/blender sh test.sh
```

The script builds a throwaway repo, makes one edit per case and checks that it shows in `git diff`.
Every new feature needs a matching `edit` + `expect` pair in `test.sh`.

## Adding something to the dump

All scene reading lives in `dump()` in `blend_textconv.py`, which runs inside Blender.

1. Write a small function that `emit()`s one line per fact. Start lines with the datablock
   kind (`mesh`, `action`, …) and indent detail lines with two spaces.
2. Sort everything by name and round floats with `num()` / `vec()`, so output stays stable.
3. Call it through `section(...)`, so a failure prints a `!` line instead of hiding the rest.
4. If the Blender API differs between versions, use `getattr` with a fallback. Don't
   check version numbers.

Keep it to one file using only the standard library and `bpy`.
