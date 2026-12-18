"""Prepare a local Playwright command for a reviewed, self-contained guide."""
import json
import sys
from pathlib import Path
from package import validate

page = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
validate(page, Path(sys.argv[3]).read_bytes() if len(sys.argv) == 4 else None)
Path(sys.argv[2]).write_text(
    "async page => { await page.setContent(" + json.dumps(page) + ");"
    " await page.evaluate(() => Promise.all([...document.images].map(i => i.decode()))); }",
    encoding="utf-8",
)
