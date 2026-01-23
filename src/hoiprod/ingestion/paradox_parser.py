from __future__ import annotations

from typing import Any

# 使用 vendored 的 pyradox-txt-parser 作为底层解析器
import pyradox.filetype.txt as pdtxt
import pyradox.datatype.tree as pdtree


def _to_python(obj: Any) -> Any:
    if isinstance(obj, pdtree.Tree):
        return obj.to_python(duplicate_action="list")
    return obj


def parse_text(s: str) -> Any:
    tree = pdtxt.parse(s, filename="<string>")
    return _to_python(tree)


def parse_file(path: str, game: str = "HoI4") -> Any:
    """解析单个 .txt 文件为 Python 内置类型结构。

    默认以 HoI4 的编码规则解析；传入绝对路径即可。
    """
    tree = pdtxt.parse_file(path, game=game, path_relative_to_game=False)
    return _to_python(tree)
