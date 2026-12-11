# makelie

Finds Makefile lines that silently do not do what they look like they do. Offline, stdlib-only Python 3.

## What's novel
Makefile linters check style. makelie checks semantics that fail quietly: the build is green, but the recipe never ran or ran differently than written.

| rule | catches |
|---|---|
| `phony-missing` | target like `test:` with no prerequisites while a `test/` dir exists: make says "up to date", recipe never runs (error) |
| `shell-var` | `echo $HOME` is really `$(H)OME`; needs `$$HOME` (error) |
| `cd-lost` | `cd dir` on its own recipe line; each line is its own shell (warning, skipped under .ONESHELL) |
| `dup-recipe` | same target given recipes twice; earlier one is dropped (warning) |
| `phony-undefined` | .PHONY lists a name with no rule (info) |

phony-missing inspects the real filesystem next to the Makefile.

## Install / run
```
python3 makelie.py [Makefile] [--format text|json] [--fail-on error|warning|info|never]
python3 -m unittest discover tests
```
Exit code 1 when a finding meets `--fail-on` (default error), so it works as a CI gate.

## Demo
`python3 makelie.py examples/Makefile` reports all five rules on the bundled example (ships an examples/test/ dir so phony-missing fires).

MIT licensed.
