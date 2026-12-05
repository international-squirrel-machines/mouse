"""Compare outputs produced from the two clean checkouts on the same runner."""

import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile


def manufacture_archive(path):
    from kicad_gerber_geometry import geometry

    with ZipFile(path) as archive:
        assert archive.testzip() is None, path
        names = archive.namelist()
        assert sum(archive.read(name).rstrip().endswith(b"M02*") for name in names) == 11, names
        assert any(name.endswith(".drl") and archive.read(name).startswith(b"M48") for name in names), names
        files = {}
        for name in names:
            data = archive.read(name)
            if name.endswith(".gbrjob"):
                job = json.loads(data)
                job.get("Header", {}).pop("CreationDate", None)
                files[name] = job
            elif data.rstrip().endswith(b"M02*"):
                files[name] = geometry(data)
            else:
                lines = data.splitlines()
                files[name] = [
                    line for line in lines
                    if b"TF.CreationDate" not in line
                    and not line.startswith((b"; Created by ", b"; DRILL file "))
                ]
        return files


def result(path):
    suffix = path.suffix
    if suffix == ".zip":
        return manufacture_archive(path)
    if suffix == ".kicad_pcb":
        from kicad_pcb_order import canonical_board

        return canonical_board(path.read_text())
    if suffix == ".rpt":
        text = path.read_text()
        assert text.strip(), path
        assert "; error" not in text, path
        return [
            line for line in text.splitlines()
            if not line.startswith(("** Created on", "ERC report ("))
        ]
    if suffix == ".stl":
        data = path.read_bytes()
        lines = data.splitlines()
        if len(lines) >= 3 and lines[0].startswith(b"solid ") and lines[-1].startswith(b"endsolid "):
            body = b"\n".join(lines[1:-1])
            facets = re.findall(rb"(?m)^ *facet normal [^\n]+\n(?:[^\n]*\n){5} *endfacet$", body)
            if facets and b"\n".join(facets) == body:
                return lines[0], lines[-1], sorted(facets)
        return data
    return path.read_bytes()


def main():
    mode, source_path, destination_path = sys.argv[1:]
    source, destination = Path(source_path), Path(destination_path)
    outputs = {
        "board": (
            "BOM.csv", "erc.rpt", "drc.rpt", "ism-mouse-cpl.csv", "ism-mouse-gerbers.zip",
            "ism-mouse.kicad_pcb", "ism-mouse.kicad_sch", "ism-mouse.kicad_pro",
        ),
        "mechanical": (
            "mouse_case_bottom.stl", "mouse_case_bottom.step",
            "mouse_case_top.stl", "mouse_case_top.step",
        ),
    }
    different = []
    for name in outputs[mode]:
        if result(source / name) == result(destination / name):
            print(f"Equivalent: {name}")
        else:
            different.append(name)
    if different:
        raise SystemExit(f"Output differences: {', '.join(different)}")


if __name__ == "__main__":
    main()
