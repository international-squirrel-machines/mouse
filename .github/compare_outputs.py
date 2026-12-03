"""Compare repro builds with normalization limited to generated metadata."""
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

UUID = re.compile(rb"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b")
DATE = re.compile(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})?")
GERBER_SUFFIXES = {".gbl", ".gbs", ".gbp", ".gbo", ".gm1", ".gtl", ".gts", ".gtp", ".gto", ".g2", ".g3", ".gbr"}


def archive_data(path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate archive names in {path}")
        contents = {}
        for name in names:
            data = archive.read(name)
            if name.endswith(".gbrjob"):
                job = json.loads(data)
                job.get("Header", {}).pop("CreationDate", None)
                data = json.dumps(job, sort_keys=True).encode()
            elif Path(name).suffix in GERBER_SUFFIXES:
                from kicad_gerber_geometry import geometry

                data = geometry(data)
            elif name.endswith(".drl"):
                data = b"\n".join(
                    DATE.sub(b"<generated-date>", line)
                    if line.startswith((b"; DRILL file ", b"; #@! TF.CreationDate,"))
                    else line
                    for line in data.splitlines()
                )
            contents[name] = data
        return contents


def stl_data(data):
    lines = data.splitlines()
    if len(lines) < 3 or not (lines[0].startswith(b"solid ") and lines[-1].startswith(b"endsolid ")):
        return data
    body = b"\n".join(lines[1:-1])
    facets = re.findall(rb"(?m)^ *facet normal [^\n]+\n(?:[^\n]*\n){5} *endfacet$", body)
    if facets and b"\n".join(facets) == body:
        return lines[0], lines[-1], sorted(facets)
    return data


def normalized(path, root):
    if path.suffix == ".zip":
        return archive_data(path)
    if path.suffix == ".kicad_pcb":
        from kicad_pcb_order import canonical_board

        return canonical_board(path.read_text(encoding="utf-8"))
    data = path.read_bytes()
    if path.suffix == ".stl":
        return stl_data(data)
    if path.suffix == ".step":
        return data
    data = data.replace(b"\r\n", b"\n").replace(str(root).encode(), b"<project-root>")
    if path.suffix == ".rpt":
        data = DATE.sub(b"<generated-date>", data)
    if path.suffix in (".kicad_sch", ".kicad_pro"):
        ids = {}
        data = UUID.sub(lambda match: ids.setdefault(
            match.group(), f"<id-{len(ids)}>".encode()
        ), data)
    return data


def paths(project, board, mechanical):
    return [
        *(project / "kicad" / f"{board}.{suffix}" for suffix in
          ("kicad_pcb", "kicad_sch", "kicad_pro")),
        *(project / "kicad" / name for name in
          ("erc.rpt", "drc.rpt", "fp-lib-table", "sym-lib-table")),
        project / "fab/BOM.csv",
        project / f"fab/{board}-cpl.csv",
        project / f"fab/{board}-gerbers.zip",
        *(project / "shell" / f"{stem}.{suffix}" for stem in mechanical
          for suffix in ("step", "stl")),
    ]


def main():
    command, group, left, project, board, *mechanical = sys.argv[1:]
    left = Path(left).resolve()
    expected = [
        path for path in paths(Path(project), board, mechanical)
        if ("shell" in path.parts) == (group == "mechanical")
    ]
    if command == "remove":
        for relative in expected:
            (left / relative).unlink(missing_ok=True)
        return 0
    right = left.parent / "candidate"
    differences = []
    for relative in expected:
        source, candidate = left / relative, right / relative
        if (not source.is_file() or not candidate.is_file() or
                not source.stat().st_size or not candidate.stat().st_size):
            differences.append(f"Missing or empty output: {relative}")
        elif normalized(source, left) != normalized(candidate, right):
            differences.append(f"Output differs: {relative}")
        else:
            print(f"Equivalent: {relative}")
    for difference in differences:
        print(difference, file=sys.stderr)
    return int(bool(differences))


if __name__ == "__main__":
    raise SystemExit(main())
