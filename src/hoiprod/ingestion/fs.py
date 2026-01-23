from __future__ import annotations

import glob
import os
from typing import Iterable, List


def list_txt_files(*dirs: str) -> List[str]:
    files: List[str] = []
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        files.extend(sorted(glob.glob(os.path.join(d, "**", "*.txt"), recursive=True)))
    return files


def read_text(path: str, encoding: str = "utf-8") -> str:
    with open(path, "r", encoding=encoding, errors="replace") as f:
        return f.read()
