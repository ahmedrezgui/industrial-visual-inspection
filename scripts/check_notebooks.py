"""Keep notebook execution results and embedded datasets out of source control."""

import json
import sys
from pathlib import Path


def is_clean(path: Path) -> bool:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    return not notebook.get("metadata", {}).get("widgets") and all(
        not cell.get("outputs")
        and not cell.get("attachments")
        and cell.get("execution_count") is None
        for cell in notebook["cells"]
    )


if __name__ == "__main__":
    dirty = [path for path in map(Path, sys.argv[1:]) if not is_clean(path)]
    for path in dirty:
        print(f"{path}: clear outputs, execution counts, attachments and widget state.")
    sys.exit(bool(dirty))
