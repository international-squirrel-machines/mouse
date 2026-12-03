# ISM Mouse

See the [device directory](mouse/README.md) for board, firmware, and assembly details.

The initial split preserves the device subtree and its generator history from
[`squirelworks/international-squirrel-machines@98f5c515`](https://github.com/squirelworks/international-squirrel-machines/tree/98f5c515602d6a5f3428cb543b7c2596f46ca887/mouse).
The parity workflow checks out that source revision alongside this repository.
It stages the shared KiCad library and the Python `ism_hw` helper from pinned
commits. The board, firmware, shell sources, and device generators live here.

The workflow runs `cmake` and compares UF2 binaries, runs each documented KiCad
generator (including its ERC and DRC checks) and compares fabrication outputs,
then runs each shell `export.sh` and compares generated STL and STEP files.
Each matrix job uploads its original and standalone outputs and generation logs.
The STEP files are retained as the source's approximate bounding-box
placeholders. The STL files contain the rendered shell geometry.

CAD verification uses the official KiCad 8.0.9 container. Its stock symbol
files use multiline pin records, while the original generator reads compact
pin tokens. Before each build, CI adjusts only the token spacing in the
container's stock symbol files. It leaves the generator source and symbol
values intact.

PCB and Gerber checks use the pinned shared comparison tools to compare
board records and plotted geometry independently of KiCad's generated UUIDs
and record order.
