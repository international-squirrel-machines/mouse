"""Prepare stock symbol pin tokens for the original compact-format parser."""

from pathlib import Path
import re

PIN_POSITION = re.compile(
    rb"\(pin\s+(\w+)\s+(\w+)\s+\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\)"
)
PIN_FIELDS = re.compile(rb'\((name|number)\s+(?=")')


for path in Path("/usr/share/kicad/symbols").glob("*.kicad_sym"):
    original = path.read_bytes()
    compact = PIN_POSITION.sub(rb"(pin \1 \2 (at \3 \4 \5)", original)
    compact = PIN_FIELDS.sub(rb"(\1 ", compact)
    if compact != original:
        path.write_bytes(compact)
