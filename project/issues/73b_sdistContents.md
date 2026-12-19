# OEC-73b: Ship only the package source in the source archives (sdist)

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Follow-up to [OEC-73](73_monorepoUvWorkspace.md). The monorepo releases (`v0.18.0`, then
`v0.19.0`) publish two files per package on PyPI: a wheel and a source archive (sdist), both built
by `uv build --package <name>` in `ci.yml`.

- **Wheels are clean:** only the package code, `py.typed`, the license and metadata.
  Same file list as 0.17.0.
- **Source archives are not.** The three `pyproject.toml` files configure only
  `[tool.hatch.build.targets.wheel]`. With no sdist setting, hatchling puts every file of
  the package folder that the package's `.gitignore` does not exclude into the sdist:

| Package | 0.19.0 sdist | With this fix | Not needed to build or install |
|---|---|---|---|
| py-toolkit | 101 files, 2.2 MB | 52 files, 68 KB | `.vscode/settings.json`, `.vscode/spellright.dict`, `tests/` with 3.3 MB (unpacked) of sample images, including a 2.2 MB `.dng` |
| whitebeard | 16 files, 336 KB | 10 files, 16 KB | `profiling/profile_indexing.py`, `tests/` with a 309 KB sample `.jpg` |
| wally | 22 files, 40 KB | 12 files, 24 KB | `tests/` |

Sizes are of the `.tar.gz`, from a local `uv build` of 0.19.0. The 0.18.0 archives have
the same content. The 0.17.0 archives from the old repos were larger (109 to 134 files,
4 to 4.8 MB unpacked each). Nothing sensitive is in the 0.18.0 or 0.19.0 archives. They are just larger than they need to be.

py-toolkit's `.vscode/` ends up in the sdist and Whitebeard's does not, because Whitebeard's
`.gitignore` lists `.vscode` and py-toolkit's does not. Both folders are tracked on
purpose (see Decisions).

---

## Changes

### 1. sdist file list

**Files:** `packages/py-toolkit/pyproject.toml`, `packages/whitebeard/pyproject.toml`,
`packages/wally/pyproject.toml`

Add, after `[tool.hatch.build.targets.wheel]`:

```toml
[tool.hatch.build.targets.sdist]
include = ["/src", "/README.md", "/LICENSE"]
```

The leading `/` is needed: hatchling reads the patterns like `.gitignore` lines, so a
bare `README.md` also matches `tests/sample-images/formats/README.md` in py-toolkit.

hatchling always adds `pyproject.toml`, `PKG-INFO` and the package's `.gitignore`
(harmless, kept). The include list is the same for
the three packages. It names what goes in rather than what stays out, so a new folder in
a package (another `profiling/`, editor settings, …) stays out of the sdist without
changing this setting.

---

## Decisions

1. **Tests and sample images are left out of the sdist.** Some Linux distributions run
   tests from the sdist, but nobody packages these projects that way, and the sample
   images are most of the archive's size. The tests stay available in the repo.
2. **The per-package `.vscode/` folders are kept** (py-toolkit and Whitebeard). The root
   `.vscode/settings.json` turns pytest off, because the three `tests` packages can't be
   collected in one session (OEC-73 section 9). To run tests from the editor, you open a
   `packages/<name>` folder, which uses these settings (interpreter `../../.venv`,
   pytest on). The include list keeps them out of the sdist, so the package
   `.gitignore` files need no change.
3. **0.18.0 and 0.19.0 stay as published.** Their archives hold nothing harmful, and
   PyPI does not allow replacing a file. The fix applies from 0.20.0.
4. **No CI check on the sdist file list.** An include list can only drop files, not add
   unexpected ones, so a separate check would not catch anything more. The verification
   below is done once by hand.
5. **No note in `AGENTS.md`.** The `[tool.hatch.build.targets.sdist]` setting in each
   `pyproject.toml` already says what the sdist contains.

---

## Verification

- `uv build --package <name> --out-dir dist` for each package, then list the sdist: only
  `src/…`, `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO` and `.gitignore`.
- The wheels have the same file list as the 0.19.0 wheels. `uv build` builds the wheel
  from the sdist, so a successful build also shows that the sdist has everything the
  wheel needs.
- CI passes (tests run from the repo, not from the sdist, so they are not affected).
- After the next release: the sdists on PyPI match the local build.
