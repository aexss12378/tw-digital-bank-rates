"""看原始碼就能擋下的錯誤：以前發生過，而且很容易再寫出來。"""

import re

import pytest

from app.site.build_site import SITE_DIR

SCRIPTS = {path.relative_to(SITE_DIR).as_posix(): path for path in SITE_DIR.rglob("*.js")}
TEMPLATE = (SITE_DIR / "page.html.j2").read_text(encoding="utf-8")


def test_every_script_is_on_the_page_once() -> None:
    included = re.findall(r'{% include "([^"]+\.js)" %}', TEMPLATE)
    assert sorted(included) == sorted(SCRIPTS), "新的檔案要寫進 page.html.j2"
    # 第一次畫出整頁時，其他檔案的東西都要準備好了。
    assert included[-1] == "page/start.js"


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_rates_are_always_written_with_percent(name: str) -> None:
    written = re.findall(r"\$\{([^{}]*)\}%", SCRIPTS[name].read_text(encoding="utf-8"))
    # 四捨五入成整數的（例如小豬存了幾成）不是利率。
    wrong = [text for text in written if not text.startswith(("percent(", "Math.round("))]
    assert not wrong, "利率要寫成 percent(利率)，全頁的寫法才會一樣"


def test_grid_columns_can_shrink_on_narrow_phones() -> None:
    # 只寫 1fr 的欄位不會縮得比內容窄，手機上就會超出框框。
    css = re.sub(r"minmax\([^()]*\)", "", TEMPLATE[: TEMPLATE.index("</style>")])
    wrong = [line.strip() for line in css.splitlines() if re.search(r"\b[\d.]+fr\b", line)]
    assert not wrong, "欄寬要寫成 minmax(0, 1fr)"
