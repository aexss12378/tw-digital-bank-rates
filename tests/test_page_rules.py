"""看原始碼就能擋下的錯誤：以前發生過，而且很容易再寫出來。"""

import re

import pytest

from app.site.build_site import SITE_DIR

TEMPLATE = (SITE_DIR / "page.html.j2").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["logic.js", "page.js"])
def test_rates_are_always_written_with_percent(name: str) -> None:
    code = (SITE_DIR / name).read_text(encoding="utf-8")
    written = re.findall(r"\$\{([^{}]*)\}%", code)
    assert written
    # 四捨五入成整數的（例如小豬存了幾成）不是利率。
    wrong = [text for text in written if not text.startswith(("percent(", "Math.round("))]
    assert not wrong, "利率要寫成 percent(利率)，全頁的寫法才會一樣"


def test_grid_columns_can_shrink_on_narrow_phones() -> None:
    # 只寫 1fr 的欄位不會縮得比內容窄，手機上就會超出框框。
    css = re.sub(r"minmax\([^()]*\)", "", TEMPLATE[: TEMPLATE.index("</style>")])
    wrong = [line.strip() for line in css.splitlines() if re.search(r"\b[\d.]+fr\b", line)]
    assert not wrong, "欄寬要寫成 minmax(0, 1fr)"
