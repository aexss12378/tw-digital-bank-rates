"""網頁程式的型別檔由 Python 的定義和網頁樣板產生，兩邊才不會各寫各的。"""

import re
from enum import StrEnum
from types import NoneType
from typing import get_args, get_type_hints, is_typeddict

from app.site.build_site import SITE_DIR, PageBank, PageOffer, PageTier

TYPES = SITE_DIR / "page-data.d.ts"
HEADER = "// 由 tests/test_page_types.py 產生，不要手動改。\n"
PLAIN = {str: "string", float: "number", int: "number", bool: "boolean", NoneType: "null"}
ELEMENTS = {"button": "HTMLButtonElement", "input": "HTMLInputElement", "svg": "SVGSVGElement"}
DRAWN = {"symbol", "g", "clipPath", "text"}


def _typescript(kind: type) -> str:
    if kind in PLAIN:
        return PLAIN[kind]
    if is_typeddict(kind):
        return kind.__name__
    if isinstance(kind, type) and issubclass(kind, StrEnum):
        return " | ".join(f'"{member}"' for member in kind)
    inner = " | ".join(_typescript(part) for part in get_args(kind))
    if getattr(kind, "__origin__", None) is not list:
        return inner
    return f"({inner})[]" if " | " in inner else f"{inner}[]"


def _page_types() -> str:
    blocks = [
        f"interface {data.__name__} {{\n"
        + "".join(f"  {name}: {_typescript(t)};\n" for name, t in get_type_hints(data).items())
        + "}\n"
        for data in (PageTier, PageOffer, PageBank)
    ]
    page = (SITE_DIR / "page.html.j2").read_text(encoding="utf-8")
    found = re.findall(r'<(\w+)\b[^>]*?\bid="([\w-]+)"', page)
    lines = [
        f'  "{name}": {ELEMENTS.get(tag, "SVGElement" if tag in DRAWN else "HTMLElement")};\n'
        for tag, name in found
    ]
    return "\n".join([HEADER, *blocks, "interface PageElements {\n" + "".join(lines) + "}\n"])


def test_page_types_match_the_data_and_the_page() -> None:
    wanted = _page_types()
    current = TYPES.read_text(encoding="utf-8") if TYPES.exists() else ""
    if current != wanted:
        TYPES.write_text(wanted, encoding="utf-8")
    assert current == wanted, f"欄位或網頁改了，已經更新 {TYPES.name}，請再跑一次檢查"
