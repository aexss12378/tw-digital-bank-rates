"""用真正的 Chrome 打開網頁，操作一遍。畫面和操作上的錯誤，只看程式碼看不出來。

日期固定在 2026-12-26，資料是假的，但長度和真的差不多。
"""

import json
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from test_site_build import _offer

from app.models import DashboardPayload, NormalizedOffer
from app.site.build_site import build_site

api = pytest.importorskip("playwright.sync_api", reason="uv run --group check 才有")

RECORD = "tw-digital-bank-rates"
# 台灣早上 8 點以前，世界標準時間還是前一天，日期最容易算錯。
NOW = "2026-12-26T07:00:00+08:00"
Open = Callable[..., Any]


def _bank(bank_id: str, account: str, *offers: tuple[str, object, dict]) -> list[NormalizedOffer]:
    return [
        _offer(
            bank_id,
            audience,
            max(rate for rate, _ in tiers),
            offer_id=f"{bank_id}:{i}",
            account_name=account,
            tiers=[{"rate": rate, "up_to": up_to} for rate, up_to in tiers],
            source_quote=f"活存年利率 {tiers[0][0]:g}%",
            **extra,
        )
        for i, (audience, tiers, extra) in enumerate(offers)
    ]


# 銀行把兩個利率相加時，會出現 2.0549999999999997 這種數字，所以很多家都用這種利率。
UGLY = 1.23 + 0.825


def _banks() -> list[NormalizedOffer]:
    month = {"benefit_days": 30, "benefit_starts": "joined", "benefit_ends": "months"}
    year_end = {"promo_end_date": "2026-12-31"}
    tasks = {"task_summary": "以下 4 選 1；當月平均財富達30萬元；台幣換外幣單筆達5,000元"}
    return [
        *_bank(
            "yuanta",
            "元大數位帳戶",
            ("new", [(12, 50000), (0.825, 499999), (1.125, None)], month | year_end),
            ("existing", [(UGLY, None)], {"promo_end_date": "2027-03-31"}),
        ),
        *_bank(
            "ubot",
            "New New Bank",
            ("new", [(10, 150000)], month | {"promo_end_date": "2027-06-30"}),
            ("existing", [(3, 400000)], {"join_by": "2026-12-31"}),
        ),
        *_bank(
            "dawho",
            "DAWHO",
            ("all", [(2.9, 300000)], tasks),
            ("all", [(UGLY, None)], {}),
        ),
        *_bank("chb", "e財寶", ("all", [(4, 100000), (1, None)], {"min_balance": 400000})),
        *_bank("fubon", "富邦數位帳戶", ("new", [(8, 100000)], {"promo_start_date": "2027-01-04"})),
        *_bank(
            "tcb", "合庫數位帳戶", ("all", [(UGLY - 0.5, None)], {"promo_end_date": "2027-01-15"})
        ),
        # 名字最長的一家。
        *_bank("rakuten", "樂天國際銀行", ("all", [(UGLY - 0.4, 500000)], {})),
        # 家數多，排名才會有收起來的，日曆同一天才會有很多家。
        *(
            offer
            for i in range(22)
            for offer in _bank(
                f"bank{i}",
                f"第{i}銀行數位帳戶",
                ("all", [(UGLY + i / 100, 100000)], {"join_by": "2026-12-31"}),
            )
        ),
    ]


# 帳戶有自己的名字的，還要看得到是哪一家銀行。
BANK_NAMES = {"ubot": "聯邦銀行", "dawho": "永豐銀行", "chb": "彰化銀行"}


def _build(folder: Path, offers: list[NormalizedOffer]) -> Path:
    data = folder / "data"
    data.mkdir()
    payload = DashboardPayload(generated_at=datetime(2026, 12, 26, tzinfo=UTC), offers=offers)
    (data / "latest.json").write_text(payload.model_dump_json(), encoding="utf-8")
    return build_site(data, folder / "docs", BANK_NAMES)


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _build(tmp_path_factory.mktemp("site"), _banks())


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    with api.sync_playwright() as playwright:
        chrome = playwright.chromium.launch(channel="chrome")
        yield chrome
        chrome.close()


# 每個測試從頭到尾看著畫面上出現過的字：利率不能有多餘的位數，也不能把程式的空值寫出來。
WATCH_TEXT = r"""
const good = /(^|[^\d.])\d+(\.\d{0,2}[1-9])?\s*%/;
function look(text) {
  if (/undefined|NaN|null|Invalid Date|\[object/.test(text)) console.error(`寫出空值：${text}`);
  if (/\d\s*%/.test(text) && !good.test(text)) console.error(`利率沒有用 percent() 寫：${text}`);
}
new MutationObserver(changes => {
  for (const { target, type, addedNodes } of changes) {
    if (type === "attributes") { look(target.ariaLabel ?? ""); continue; }
    for (const added of addedNodes) {
      const node = added.nodeType === 1 ? added : added.parentElement;
      if (!node) continue;
      for (const part of [node, ...node.querySelectorAll("*")]) {
        if (part.closest("script, style")) continue;
        look(part.ariaLabel ?? "");
        for (const text of part.childNodes) {
          if (text.nodeType !== 3) continue;
          // 「%」常常另外放在小字裡，數字在它前面。
          const alone = text.data.trim() === "%";
          look(alone ? `${part.previousSibling?.textContent ?? ""}%` : text.data);
        }
      }
    }
  }
}).observe(document, { subtree: true, childList: true, attributes: true,
  attributeFilter: ["aria-label"] });
"""


@pytest.fixture
def errors() -> list[str]:
    return []


@pytest.fixture
def show(browser: Any, site: Path, errors: list[str]) -> Iterator[Open]:
    """打開網頁；record 是先存在瀏覽器裡的紀錄。過程中網頁程式出錯，測試就不過。"""
    contexts = []

    def note(message: Any) -> None:
        # 平常沒有 move.js，找不到是正常的。
        if message.type == "error" and "move.js" not in message.location.get("url", ""):
            errors.append(message.text)

    def start(
        width: int = 390,
        record: dict | None = None,
        page_file: Path = site,
        still: bool = True,
        script: str = "",
    ) -> Any:
        context = browser.new_context(
            viewport={"width": width, "height": 800},
            # 手機的捲軸不佔寬度；用電腦的模式，在 Linux 上會窄 15px。
            is_mobile=width <= 700,
            has_touch=width <= 700,
            timezone_id="Asia/Taipei",
            locale="zh-TW",
            reduced_motion="reduce" if still else "no-preference",
        )
        contexts.append(context)
        context.set_default_timeout(3000)
        page = context.new_page()
        page.add_init_script(WATCH_TEXT)
        page.add_init_script(script)
        page.clock.set_fixed_time(NOW)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", note)
        page.goto(page_file.as_uri())
        if record is not None:
            page.evaluate(
                "([key, text]) => localStorage.setItem(key, text)", [RECORD, json.dumps(record)]
            )
            page.reload()
        return page

    yield start
    for context in contexts:
        context.close()
    assert errors == []


def _record(**accounts: dict) -> dict:
    return {"at": 1, "accounts": accounts, "past": [], "plan": None}


def _saved(page: Any) -> dict:
    return page.evaluate("key => JSON.parse(localStorage.getItem(key))", RECORD)


MINE = _record(
    yuanta={"view": "new", "offer": "yuanta:0", "amount": 50000, "start": "2026-12-20"},
    ubot={"view": "new", "offer": "ubot:0", "amount": 1388888, "start": "2026-12-01"},
    chb={"view": "existing", "offer": "chb:0", "amount": None},
    tcb={"view": "existing", "offer": "tcb:0", "amount": 100000},
)

# 框框裡的東西不能超出框框，一行的字不能折行或被切掉。
LAYOUT = """() => {
  const boxes = [".more", ".terms", ".month", ".agenda", ".jars", ".sheet", ".ticket", ".bubble",
    ".undo", ".calc", ".split-result", ".extra", ".spare", ".tabs", ".hero", ".earners",
    ".earners button"].join();
  const oneLine = ["#agenda-soon", "#undo-text", "#undo-total", ".about span", ".rate", ".earn",
    ".metals", ".put", ".get", ".gain", ".extra small span", "#split-homes",
    ".bank-name", ".spare .muted", ".tag", ".coin span", ".calc-open span", ".rank"].join();
  const whole = [oneLine, ".spare small"].join();
  const wrong = new Set(), root = document.documentElement;
  const seen = node => node.checkVisibility({ opacityProperty: true });
  const name = node => `${node.localName}#${node.id}.${node.classList}「${node.textContent}」`;
  if (root.scrollWidth > root.clientWidth) wrong.add(`整頁比螢幕寬：${root.scrollWidth}`);
  for (const box of document.querySelectorAll(boxes)) {
    if (!seen(box)) continue;
    const frame = box.getBoundingClientRect();
    for (const node of box.querySelectorAll("*")) {
      if (!seen(node) || node.closest("svg svg, svg *, .out, .token, .spoken")) continue;
      const { left, right, width } = node.getBoundingClientRect();
      const out = left < frame.left - 1 || right > frame.right + 1;
      if (width && out) wrong.add(`${name(node)} 超出 ${box.className}`);
    }
  }
  // 固定在螢幕上的幾塊不能互相蓋住，不然按不到。
  const bars = [...document.querySelectorAll(".undo, .tabs, .calc-open")].filter(seen);
  for (const [i, one] of bars.entries()) {
    const a = one.getBoundingClientRect();
    for (const other of bars.slice(i + 1)) {
      const b = other.getBoundingClientRect();
      const beside = a.right <= b.left || b.right <= a.left;
      const above = a.bottom <= b.top || b.bottom <= a.top;
      if (!beside && !above) wrong.add(`${one.className} 和 ${other.className} 重疊`);
    }
  }
  for (const node of document.querySelectorAll(whole)) {
    if (!seen(node) || !node.textContent) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const lines = [...range.getClientRects()].filter(r => r.width > 1);
    // 兩段字上下完全沒有重疊，就是折成兩行。
    const folded = lines.some(a => lines.some(b => b.top >= a.bottom - 1));
    if (folded && node.matches(oneLine)) wrong.add(`${name(node)} 折成兩行`);
    const cut = node.clientWidth && node.scrollWidth > node.clientWidth + 1;
    if (cut) wrong.add(`${name(node)} 被切掉`);
  }
  return [...wrong];
}"""


def _look(page: Any) -> list[str]:
    return page.evaluate(LAYOUT)


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1200])
def test_everything_fits_on_every_screen(show: Open, width: int) -> None:
    page = show(width, MINE)
    for tab in ("rank", "split", "mine") if width <= 700 else ("all",):
        if tab != "all":
            page.click(f"#tabs [data-go={tab}]")
        assert _look(page) == [], tab
        if tab in ("rank", "all"):
            for card in page.locator("#ranking .open").all()[:8]:
                card.click()
            page.evaluate(
                "document.querySelectorAll('#ranking details, .full').forEach(x => {"
                "x.open = true; x.hidden = false; })"
            )
            assert _look(page) == [], "打開卡片"
        if tab == "split":
            for key in ("8", "0", "="):
                page.click(f'[data-key="{key}"]')
            assert _look(page) == [], "算完分錢"
            page.click("#split-pick")
            assert page.locator(".spare").count() > 9
            assert _look(page) == [], "選我有的帳戶"
        if tab in ("mine", "all"):
            page.locator(".jar", has_text="元大").locator(".start").click()
            assert page.locator(".month .day").first.is_visible()
            assert _look(page) == [], "選日期"


@pytest.mark.parametrize("width", [320, 360, 390])
def test_message_after_saving_fits_on_phones(show: Open, width: int) -> None:
    page = show(width, MINE)
    page.click("#tabs [data-go=rank]")
    page.locator("#ranking .coin input:not(:checked)").nth(1).click()
    assert page.locator("#undo.with-pig").is_visible()
    assert _look(page) == []


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1200])
def test_message_with_a_choice_fits(show: Open, tmp_path: Path, width: int) -> None:
    # 名稱和利率都用最長的。手機看排名時小豬在訊息條裡，看「我的」時不在。
    year = {"promo_end_date": "2027-12-31"}
    banks = _bank(
        "long",
        "樂天國際銀行數位帳戶",
        ("new", [(12.345, 99990000)], year),
        ("existing", [(1.435, 99990000)], year),
    )
    page = show(width, None, _build(tmp_path, banks))
    bar = page.locator("#undo")

    def fits(*buttons: str) -> None:
        assert _look(page) == [], bar.inner_text()
        assert bar.locator("button:visible").all_inner_texts() == list(buttons)
        sizes = bar.locator("button:visible").evaluate_all(
            "all => all.map(x => x.getBoundingClientRect()).map(x => [x.width, x.height])"
        )
        assert min(min(size) for size in sizes) >= 44, sizes

    _press_coin(page, "樂天國際銀行")
    fits("我是舊戶", "復原")
    page.click("#undo-old")
    fits("復原")
    page.click("#undo-button")
    if width > 700:
        return
    _press_coin(page, "樂天國際銀行")
    _press_coin(page, "樂天國際銀行")
    page.click("#tabs [data-go=mine]")
    fits("我是舊戶", "復原")
    page.click("#undo-old")
    assert not page.locator("#undo.with-pig").is_visible()
    fits("復原")
    # 不會有的組合也先試過：小豬不在訊息條裡，又要選。
    page.evaluate("offerUndo('樂天國際銀行 先當新戶算 12.345%', () => {}, undefined, () => {})")
    fits("我是舊戶", "復原")


@pytest.mark.parametrize(
    "wrong",
    ["活存 2.0549999999999997%", "3.10<small>%</small>", "每月 undefined 元", "<p>NaN 元</p>"],
)
def test_wrong_text_on_the_page_is_noticed(show: Open, errors: list[str], wrong: str) -> None:
    # 每個測試都靠 WATCH_TEXT 看著，所以先確定它看得出來。
    page = show(1200)
    page.click("#more-banks")
    assert "2.055%" in page.locator("#ranking").inner_text()
    assert errors == []
    page.evaluate("html => { document.querySelector('#said').innerHTML = html; }", wrong)
    page.wait_for_function("() => true")
    assert errors
    errors.clear()


# 按下一個還沒按過的東西，回傳它是什麼；全部按過就回傳 null。同一類的只按一次。
PRESS = """() => {
  window.pressed ??= new Set();
  window.seen ??= new Set();
  // 「清除我的資料」會重新載入網頁，另外測。
  const boxes = "input:is([type=checkbox], [type=radio])";
  const kinds = ["button:not(#clear)", "summary", boxes, ".piece"];
  const found = new Map();
  for (const node of document.querySelectorAll(kinds.join())) {
    if (node.disabled || !node.checkVisibility()) continue;
    const place = (node.closest("[id]")?.id ?? "").replace(/^more-.*/, "more");
    const name = node.dataset.key ?? node.dataset.go ?? node.getAttribute("class");
    const kind = `${place} ${node.localName} ${name ?? node.textContent.replace(/[\\d.,]+/g, "")}`;
    if (!pressed.has(kind) && !found.has(kind)) found.set(kind, node);
  }
  if (!found.size) return null;
  // 剛展開的先按，不然會被別的按鈕收起來。
  const kind = [...found.keys()].find(key => !seen.has(key)) ?? found.keys().next().value;
  for (const key of found.keys()) seen.add(key);
  pressed.add(kind);
  found.get(kind).dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
  return kind;
}"""
# 每家都存 9,999 萬元，數字最長的時候也要放得下。
MANY = _record(
    **{
        bank: account | {"amount": 99990000}
        for bank, account in (
            *MINE["accounts"].items(),
            *((f"bank{i}", {"view": "existing", "offer": f"bank{i}:0"}) for i in range(12)),
        )
    }
)


@pytest.mark.parametrize("record", [None, MINE, MANY], ids=["沒有帳戶", "4 家", "16 家"])
@pytest.mark.parametrize("width", [320, 360, 1200])
def test_everything_can_be_pressed(show: Open, width: int, record: dict | None) -> None:
    """新加的按鈕也會自動按到。每按一次都檢查排版；網頁程式出錯也不過（見 show）。"""
    page = show(width, record)
    pressed: list[str] = []
    # 第一輪會把一些視窗關掉，裡面的還沒按到，所以再按一輪。
    for _ in range(2):
        while kind := page.evaluate(PRESS):
            pressed.append(kind)
            assert _look(page) == [], pressed
            assert len(pressed) < 300, "同一個東西一直按不完"
        page.evaluate("pressed.clear()")
    assert len(set(pressed)) > 40
    # 按完以後的紀錄，重新打開也要一樣。
    before = _saved(page)["accounts"]
    page.reload()
    assert _saved(page)["accounts"] == before


def test_page_without_any_offer_still_works(show: Open, tmp_path: Path) -> None:
    page = show(390, MINE, _build(tmp_path, []))
    assert page.get_by_text("目前沒有可以排名的優惠").is_visible()


def test_tab_shows_the_pig(show: Open) -> None:
    # 找不到檔案或圖畫壞了，decode() 都會失敗。
    show().evaluate("""async () => {
      const icon = new Image();
      icon.src = document.querySelector("link[rel=icon]").href;
      await icon.decode();
    }""")


def test_only_what_is_shown_gets_built(show: Open) -> None:
    page = show(1200)
    # 28 家裡只列前 20 家；卡片裡的內容打開才建立。
    assert page.locator("#ranking .bank").count() == 20
    assert page.locator("#ranking .offer").count() == 0
    page.locator("#ranking .open").first.click()
    assert page.locator("#ranking .offer").count() > 0


def test_whole_card_opens_but_not_the_coin(show: Open) -> None:
    page = show(390)
    card = page.locator("#ranking .bank").first
    # 內容比較高的卡片，最下面也要點得開。
    page.add_style_tag(content=".main { min-height: 120px !important; }")
    box = card.locator(".main").bounding_box()
    for x, y in ((8, 8), (box["width"] / 2, box["height"] - 8)):
        before = card.locator(".more").is_visible()
        page.mouse.click(box["x"] + x, box["y"] + y)
        assert card.locator(".more").is_visible() != before
    card.locator(".coin input").click()
    assert not card.locator(".more").is_visible()


@pytest.mark.parametrize("width", [320, 390, 1200])
def test_coin_looks_like_a_button(show: Open, width: int) -> None:
    # 有人以為硬幣只是插圖：要有字說明按了會怎樣，也要有自己的底色。
    page = show(width)
    card = page.locator("#ranking .bank").first
    coin = card.locator(".coin")

    def color(selector: str) -> str:
        return card.locator(selector).evaluate("node => getComputedStyle(node).backgroundColor")

    assert coin.inner_text() == "投進"
    assert color(".coin") not in ("rgba(0, 0, 0, 0)", color(".sheet"))
    box = coin.bounding_box()
    assert box["height"] >= 44 and box["width"] >= 38, box
    coin.click()
    assert coin.inner_text() == "已投"
    assert _look(page) == []


def test_coins_cannot_be_pressed_while_cards_are_moving(show: Open) -> None:
    page = show(1200, still=False)
    moved, pressable = page.evaluate("""() => new Promise(done => {
      const coins = [...document.querySelectorAll("#ranking .coin")];
      const cards = [...document.querySelectorAll("#ranking .bank")];
      const seen = [];
      const look = () => {
        if (!cards.some(card => card.getAnimations().length)) {
          return done([seen.length > 0, seen.includes(true)]);
        }
        seen.push(coins.some(coin => getComputedStyle(coin).pointerEvents !== "none"));
        requestAnimationFrame(look);
      };
      coins[0].querySelector("input").click();
      look();
    })""")
    assert moved and not pressable
    page.wait_for_function("() => !document.body.classList.contains('moving')")


def test_ranking_stays_where_it_is(show: Open) -> None:
    page = show(1200)
    tops = page.evaluate("""() => {
      const ranking = document.querySelector("#ranking");
      const coin = ranking.querySelector(".coin input");
      const top = () => Math.round(ranking.getBoundingClientRect().top);
      scrollTo(0, ranking.getBoundingClientRect().top + scrollY - 200);
      // 第一家投進去、復原、再投進去、拿出來，上面的存摺會跟著出現和消失。
      return [top(), ...[coin, document.querySelector("#undo-button"), coin, coin]
        .map(button => { button.click(); return top(); })];
    }""")
    assert max(tops) - min(tops) <= 2, tops


def _press_coin(page: Any, account: str) -> None:
    page.locator("#ranking .bank", has_text=account).locator(".coin input").click()


def _said(page: Any) -> list[str]:
    """訊息條、給螢幕閱讀器聽的、存摺上的方案。看不到的不算。"""
    return [
        page.locator("#undo:visible #undo-text").inner_text(),
        page.locator("#said").text_content(),
        *page.locator(".jar .pick").all_text_contents(),
    ]


def test_coin_says_which_plan_it_uses_and_can_change_it(show: Open) -> None:
    page = show(1200)
    old = page.locator("#undo-old")
    _press_coin(page, "New New Bank")
    assert _said(page) == [
        "New New Bank 先當新戶算 10%",
        "New New Bank 已放進撲滿，先當新戶算 10%",
        "新戶 10%",
    ]
    before = _saved(page)
    assert page.locator(".jar input[type=number]").input_value() == "15"

    old.click()
    assert _said(page) == [
        "New New Bank 改當舊戶算 3%",
        "New New Bank 改當舊戶算 3%",
        "舊戶 3%",
    ]
    # 金額也換成舊戶方案的；變成舊戶會記得，黃券也拿掉。
    assert page.locator(".jar input[type=number]").input_value() == "40"
    assert _saved(page)["past"] == ["ubot"]
    card = page.locator("#ranking .bank", has_text="New New Bank")
    assert not card.locator(".ticket").first.is_visible()
    assert not old.is_visible()

    # 只回到按「我是舊戶」之前，帳戶還在小豬裡。
    page.click("#undo-button")
    assert _saved(page) | {"at": None} == before | {"at": None}
    assert page.locator(".jar .pick").inner_text() == "新戶 10%"
    assert card.locator(".ticket").first.is_visible()


def test_message_on_phones_says_the_plan_without_the_name(show: Open) -> None:
    page = show(390)
    _press_coin(page, "New New Bank")
    assert page.locator("#undo-text").inner_text() == "先當新戶算 10%"
    page.locator("#undo-old").tap()
    assert page.locator("#undo-text").inner_text() == "改當舊戶算 3%"


@pytest.mark.parametrize(
    "account, said, pick",
    [("DAWHO", "2.9%", "2.9%"), ("e財寶", "4%", "4%"), ("富邦", "1/4 開始", "選方案")],
)
def test_no_choice_when_everybody_gets_the_same(
    show: Open, account: str, said: str, pick: str
) -> None:
    page = show(1200)
    page.locator("#more-banks").click()
    _press_coin(page, account)
    assert not page.locator("#undo-old").is_visible()
    assert _said(page)[1:] == [f"{account} 已放進撲滿，{said}", pick]


@pytest.mark.parametrize(
    "extra, said",
    [
        ([], "舊戶沒有優惠"),
        ([("existing", [(2, None)], {"promo_start_date": "2027-01-01"})], "舊戶優惠 1/1 開始"),
    ],
)
def test_existing_customer_without_any_offer_is_told_so(
    show: Open, tmp_path: Path, extra: list, said: str
) -> None:
    offer = ("new", [(8, 100000)], {"promo_end_date": "2027-06-30"})
    page = show(1200, None, _build(tmp_path, _bank("fubon", "富邦數位帳戶", offer, *extra)))
    _press_coin(page, "富邦")
    page.click("#undo-old")
    assert _said(page)[:2] == [f"富邦 {said}"] * 2
    assert _saved(page)["accounts"]["fubon"]["offer"] is None
    assert _saved(page)["past"] == ["fubon"]


def test_message_with_a_choice_stays_longer(show: Open) -> None:
    page = show(390)
    bar = page.locator("#undo")
    for account, seconds in (("DAWHO", 4), ("New New Bank", 8)):
        page.locator("#ranking .bank", has_text=account).locator(".coin").tap()
        page.clock.run_for(seconds * 1000 - 500)
        assert bar.is_visible(), account
        page.clock.run_for(1000)
        assert not bar.is_visible(), account
    # 手機點過的地方會一直算「滑鼠停在上面」，不能因此不收起來。
    page.locator("#more-banks").tap()
    page.locator("#ranking .bank", has_text="元大").locator(".coin").tap()
    page.locator("#undo-old").tap()
    page.clock.run_for(4500)
    assert not bar.is_visible()


@pytest.mark.parametrize("account", ["New New Bank", "e財寶", "DAWHO"])
def test_saved_offer_is_the_one_on_the_card(show: Open, account: str) -> None:
    page = show(1200)
    card = page.locator("#ranking .bank", has_text=account)
    ticket = card.locator(".ticket")
    shown = (
        (ticket if ticket.is_visible() else card.locator(".sheet")).locator(".rate").inner_text()
    )
    card.locator(".coin input").click()
    jar = page.locator(".jar", has_text=account)
    assert jar.locator(".pick").inner_text().split()[-1] == shown.replace("最高", "").strip()
    # 剛投進去的人還是新戶，優惠結束後才變成舊戶。
    assert _saved(page)["past"] == []


def test_rates_below_the_line_are_gray_everywhere(show: Open) -> None:
    page = show(1200)
    page.locator("#more-banks").click()
    cards = page.locator("#ranking .sheet .rate:not(:empty)").evaluate_all(
        "all => all.map(x => [parseFloat(x.textContent.replace('最高', '')), x.matches('.weak')])"
    )
    assert {weak for _, weak in cards} == {True, False}
    # 2% 是 config 裡的基準線。
    assert [rate for rate, weak in cards if weak != (rate < 2)] == []


def test_changes_are_still_there_after_reopening(show: Open) -> None:
    page = show(1200)
    page.locator("#ranking .bank", has_text="New New Bank").locator(".coin input").click()
    page.locator(".jar input[type=number]").fill("3")
    page.reload()
    assert page.locator(".jar input[type=number]").input_value() == "3"
    # 拿出小豬以後，也還記得。
    page.locator(".jar").hover()
    page.locator(".jar .out").click()
    page.reload()
    assert page.locator(".jar").count() == 0
    assert _saved(page)["accounts"] == {}


def test_backup_can_be_restored_after_clearing(show: Open, tmp_path: Path) -> None:
    page = show(1200, MINE)
    page.get_by_text("資料說明").click()
    before = _saved(page) | {"at": None}
    with page.expect_download() as download:
        page.click("#backup")
    download.value.save_as(tmp_path / "backup.json")
    page.click("#clear")
    # 按第一次只是詢問。
    assert page.locator(".jar").count() == 4
    page.click("#clear")
    page.wait_for_function("() => !document.querySelector('.jar')")
    page.get_by_text("資料說明").click()
    with page.expect_file_chooser() as chooser:
        page.click("#restore")
    chooser.value.set_files(tmp_path / "backup.json")
    page.wait_for_function("() => document.querySelectorAll('.jar').length === 4")
    assert _saved(page) | {"at": None} == before
    # 選錯檔案時，紀錄不能變。
    for wrong in (b"hello", b"[]", b'{"accounts": {"tcb": {"amount": "many"}}, "past": []}'):
        page.evaluate("document.querySelector('#unsaved').hidden = true")
        page.locator("#backup-file").set_input_files(
            {"name": "wrong.json", "mimeType": "application/json", "buffer": wrong}
        )
        page.get_by_text("這不是這個網頁的備份檔").wait_for()
        assert _saved(page) | {"at": None} == before


def test_two_tabs_do_not_overwrite_each_other(show: Open) -> None:
    old = show(1200, MINE)
    new = old.context.new_page()
    new.clock.set_fixed_time(NOW)
    new.goto(old.url)
    amount = "input[aria-label^=合庫][type=number]"
    new.fill(amount, "3")
    old.fill(amount, "7")
    # 舊的那一頁重新載入，看到的是新的那一頁改的。
    old.wait_for_function("css => document.querySelector(css)?.value === '3'", arg=amount)
    assert _saved(new)["accounts"]["tcb"]["amount"] == 30000


def test_automatic_backup_writes_every_change(show: Open, site: Path) -> None:
    # 瀏覽器只准一般網址用檔案功能，所以假裝網頁放在 localhost；檔案存在瀏覽器自己的空間。
    page = show(1200, MINE)
    page.route(
        "http://localhost/**",
        lambda route: (
            route.fulfill(path=file)
            if (file := site.parent / route.request.url.split("/", 3)[3]).is_file()
            else route.fulfill(content_type="text/javascript", body="")
        ),
    )
    file = "(await navigator.storage.getDirectory()).getFileHandle('backup.json'"
    page.add_init_script(f"window.showSaveFilePicker = async () => {file}, {{ create: true }});")

    def backed_up() -> dict:
        page.wait_for_function(
            """() => document.querySelector("#auto-backup").textContent.startsWith("已自動備份")"""
        )
        return json.loads(page.evaluate(f"async () => (await (await {file})).getFile()).text()"))

    page.goto("http://localhost/index.html")
    page.locator("#ranking .bank", has_text="New New Bank").locator(".coin input").click()
    page.get_by_text("資料說明").click()
    page.click("#auto-backup")
    assert list(backed_up()["accounts"]) == ["ubot"]
    for amount in (3, 5):
        page.fill(".jar input[type=number]", str(amount))
        page.wait_for_function("() => document.querySelector('#auto-backup').disabled")
        assert backed_up()["accounts"]["ubot"]["amount"] == amount * 10000
        page.reload()


def test_day_the_account_was_opened_changes_the_days_left(show: Open) -> None:
    page = show(1200, MINE)
    jar = page.locator(".jar", has_text="元大")
    assert jar.locator(".start").inner_text() == "剩 24 天"
    jar.locator(".start").click()
    jar.locator(".month .day", has_text=re.compile("^10$")).click()
    assert jar.locator(".start").inner_text() == "剩 14 天"
    page.reload()
    assert jar.locator(".start").inner_text() == "剩 14 天"
    # 不知道哪天開戶時，只能說可以領幾天，不能說剩幾天。
    jar.locator(".start").click()
    jar.locator(".month").get_by_text("清除").click()
    assert jar.locator(".start").inner_text() == "可領 30 天"


def test_reminders_on_the_page_can_be_downloaded(show: Open, site: Path) -> None:
    page = show(1200, MINE)
    links = page.locator(".calendar[href]").evaluate_all(
        "all => all.map(a => a.getAttribute('href'))"
    )
    assert links and all((site.parent / link).is_file() for link in links)


def test_record_from_older_versions_still_opens(show: Open) -> None:
    old = MINE | {"past": ["tcb"], "plan": {"total": 800000, "way": "most", "skip": ["yuanta"]}}
    page = show(1200, old)
    assert page.locator(".jar").count() == 4
    # 更早以前分成三份存。
    page.evaluate(
        """accounts => {
      localStorage.clear();
      localStorage.setItem("jars", JSON.stringify(accounts));
    }""",
        {"yuanta": {"view": "existing", "amount": None}, "gone_bank": {"view": "new"}},
    )
    page.reload()
    assert page.locator(".jar").count() == 1


def _take_out(page: Any) -> None:
    page.locator(".jar", has_text="元大").hover()
    page.locator(".jar", has_text="元大").locator(".out").click()


def _empty_with_keyboard(page: Any) -> None:
    amount = page.locator(".jar", has_text="元大").locator("input[type=number]")
    amount.fill("0")
    amount.press("Enter")


def _use_the_split(page: Any) -> None:
    page.click("#calc-open")
    _calculate(page, "9", "0")
    # 改成舊戶的銀行，復原後也要變回新戶。
    page.locator(".envelope", has_text="New New Bank").locator(".who-am-i").click()
    page.click("#split-apply")


@pytest.mark.parametrize(
    "act",
    [
        lambda page: (
            page.locator("#ranking .bank", has_text="New New Bank").locator(".coin input").click()
        ),
        lambda page: page.locator("#ranking .bank:not(.in) .coin input").first.click(),
        _take_out,
        _empty_with_keyboard,
        _use_the_split,
    ],
    ids=["拿出來", "投進去", "按叉叉", "改成 0", "照分法換掉"],
)
def test_undo_puts_everything_back(show: Open, act: Callable[[Any], None]) -> None:
    page = show(1200, MINE | {"past": ["dawho"]})

    def shown() -> list[object]:
        saved = _saved(page)
        jars = page.locator(".jar input[type=number]")
        return [saved["accounts"], saved["past"], [x.input_value() for x in jars.all()]]

    before = shown()
    act(page)
    assert shown() != before
    page.click("#undo-button")
    assert shown() == before


def test_undo_keeps_an_account_out_of_the_split(show: Open) -> None:
    page = show(1200, _record() | {"past": ["dawho"]})
    page.click("#calc-open")
    _calculate(page, "9", "0")
    page.locator(".have", has_text="DAWHO").click()
    before = _saved(page)["plan"]
    assert before["skip"] == ["dawho"]
    _press_coin(page, "DAWHO")
    assert _saved(page)["plan"]["skip"] == []
    page.click("#undo-button")
    assert _saved(page)["plan"] == before


def test_choosing_an_existing_customer_offer_remembers_it(show: Open) -> None:
    page = show(1200, MINE)
    jar = page.locator(".jar", has_text="元大")
    jar.locator(".pick").click()
    jar.locator(".plan .chip", has_text="舊戶").click()
    assert jar.locator(".pick").inner_text() == "舊戶 2.055%"
    assert _saved(page)["past"] == ["yuanta"]
    page.reload()
    assert jar.locator(".pick").inner_text() == "舊戶 2.055%"


def test_each_account_says_what_to_watch_out_for(show: Open) -> None:
    page = show(
        1200,
        _record(
            chb={"view": "existing", "offer": "chb:0", "amount": 100000},
            ubot={"view": "existing", "offer": "ubot:1", "amount": 500000},
            tcb={"view": "existing", "offer": "tcb:0", "amount": 100000},
            yuanta={"view": "new", "offer": "yuanta:0", "amount": None, "start": "2026-10-01"},
            dawho={"view": "existing", "offer": "gone", "amount": None},
        ),
    )
    said = {
        jar.locator("h3").inner_text(): jar.locator(".calendar, .start, .days")
        .filter(visible=True)
        .all_inner_texts()
        for jar in page.locator(".jar").all()
    }
    assert said == {
        "e財寶": ["要存到 40 萬元"],
        "New New Bank": ["多存了 10 萬元"],
        "合庫": ["剩 20 天"],
        "元大": ["新戶優惠結束"],
        "DAWHO": [],
    }
    # 變成舊戶時錢還在裡面，沒填過的金額也不能跟著改。
    yuanta = page.locator(".jar", has_text="元大")
    assert yuanta.locator("input[type=number]").input_value() == "5"


def test_existing_customers_do_not_see_new_customer_offers(show: Open) -> None:
    page = show(1200, _record() | {"past": ["ubot"]})
    card = page.locator("#ranking .bank", has_text="New New Bank")
    card.locator(".open").click()
    text = card.text_content()
    assert "舊戶" in text and "新戶" not in text


def test_ranking_is_the_middle_tab(show: Open) -> None:
    tabs = show(390).locator("#tabs button")
    assert tabs.all_inner_texts() == ["分錢", "排名", "我的"]


def test_phone_opens_on_the_ranking_even_with_accounts(show: Open) -> None:
    # 打開之前瀏覽器裡就有紀錄，和隔天再打開一樣。
    saved = json.dumps(json.dumps(MINE))
    page = show(390, script=f"localStorage.setItem('{RECORD}', {saved})")
    assert page.locator(".jar").count() == len(MINE["accounts"])
    assert page.locator("#tabs [aria-current]").all_inner_texts() == ["排名"]
    assert page.locator("#ranking .bank").first.is_visible()
    assert not page.locator("#jars").is_visible()


@pytest.mark.parametrize("left_on", ["split", "mine"])
def test_phone_opens_on_the_ranking_wherever_it_was_left(show: Open, left_on: str) -> None:
    page = show(390, MINE)
    page.click(f"#tabs [data-go={left_on}]")
    # 加高，每一頁才都捲得動。
    page.add_style_tag(content="main { min-height: 2000px; }")
    page.evaluate("scrollTo(0, 500)")
    assert page.evaluate("scrollY") == 500
    page.reload()
    assert page.locator("#tabs [aria-current]").all_inner_texts() == ["排名"]
    assert page.locator("#ranking .bank").first.is_visible()
    # 瀏覽器會在打開後才捲回原本的位置，所以等一下再看：要從排名的最上面開始。
    page.wait_for_timeout(200)
    assert page.evaluate("scrollY") == 0


@pytest.mark.parametrize("width", [390, 1200])
def test_accounts_with_their_own_name_say_which_bank(show: Open, width: int) -> None:
    page = show(width)
    accounts = {"ubot": "New New Bank", "dawho": "DAWHO", "chb": "e財寶"}
    page.click("#more-banks")
    for bank_id, account in accounts.items():
        facts = page.locator("#ranking .bank", has_text=account).locator(".sheet .facts")
        # 電腦寫在帳戶名稱前面，手機寫在說明最前面，都只寫一次。
        assert facts.inner_text().count(BANK_NAMES[bank_id]) == 1
    # 「元大」已經看得出是哪一家，不必再寫一次。
    yuanta = page.locator("#ranking .bank", has_text="元大").locator(".sheet .facts")
    assert yuanta.inner_text().count("元大") == 1
    page.click("#calc-open" if width > 700 else "#tabs [data-go=split]")
    page.click("#split-pick")
    for bank_id, account in accounts.items():
        spare = page.locator(".spare", has_text=account)
        assert spare.inner_text().split() == [BANK_NAMES[bank_id], *account.split()]
    assert page.locator(".spare", has_text="元大").inner_text() == "元大"


@pytest.mark.parametrize("width", [320, 360, 390, 1200])
def test_ranking_cards_say_only_what_matters(show: Open, tmp_path: Path, width: int) -> None:
    # 要寫的最多的一家：銀行名稱、金額、要做任務、快到期，還有新戶優惠。
    soon = {"promo_end_date": "2026-12-31"}
    task = {"task_summary": "每月刷卡 3 次", "unclear": "官網沒寫能不能接著領"}
    banks = [
        *_bank(
            "chb",
            "e財寶",
            ("new", [(2.5, 400000), (1, None)], soon | task | {"benefit_days": 90}),
            ("existing", [(4, 400000), (1, None)], soon | task),
            ("existing", [(1.03, 400000), (0.5, None)], soon),
        ),
        *_bank("ubot", "New New Bank", ("all", [(2.2, 1000000)], {})),
    ]
    page = show(width, None, _build(tmp_path, banks))
    phone = width <= 700
    full, short = page.locator("#ranking .bank").all()
    chb, ubot = ("彰化銀行・", "聯邦銀行・") if phone else ("", "")
    # 手機上日期前面有時鐘，不另外寫「到」和「前加入」。
    ends, join = ("12/31", "12/31") if phone else ("到 12/31", "12/31 前加入")
    assert full.locator(".sheet .about").inner_text() == f"{chb}40 萬 任務 {ends}"
    assert full.locator(".ticket .about").inner_text() == f"新戶 3 個月 任務 {join}"
    assert short.locator(".sheet .about").inner_text() == f"{ubot}100 萬"
    if not phone:
        return
    # 名稱和說明各一行，要寫的最多也一樣。
    heights = [card.locator(".sheet").bounding_box()["height"] for card in (full, short)]
    assert max(heights) <= 64, heights


@pytest.mark.parametrize("width", [320, 360, 390])
def test_facts_on_phone_cards_fit_in_two_lines(show: Open, width: int) -> None:
    page = show(width)
    page.click("#more-banks")
    facts = page.locator("#ranking .about:visible")
    assert facts.count() > 10
    lines = facts.evaluate_all(
        "all => all.map(x => "
        "[x.offsetHeight / parseFloat(getComputedStyle(x).lineHeight), x.textContent])"
    )
    assert [text for count, text in lines if count > 2.2] == []


def test_every_kind_of_tag_is_easy_to_read(show: Open) -> None:
    # 標籤會放在白卡片、投過的黃卡片和黃券上；半透明的底色要和後面的顏色疊起來算。
    contrast = show(390).evaluate("""() => {
      const parts = color => {
        const [r, g, b, a = 1] = color.match(/[\\d.]+/g).map(Number);
        return [r, g, b, a];
      };
      const light = rgb => {
        const [r, g, b] = rgb.map(x => x / 255)
          .map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4);
        return .2126 * r + .7152 * g + .0722 * b;
      };
      const places = {
        white: ["sheet", "main", [255, 255, 255]],
        kept: ["in", "main", [255, 231, 151]],
        ticket: ["ticket", "", [255, 217, 95]],
      };
      const names = [...Object.keys(TAG_TEXT), "ends", "soon", "kept"];
      const all = Object.entries(places)
        .flatMap(([place, spot]) => names.map(name => [place, spot, name]));
      return all.map(([place, [outer, inner, behind], name]) => {
        const node = makeTag(tagOf(name, "字")), box = el("div", outer, el("div", inner, node));
        document.body.append(box);
        const style = getComputedStyle(node), [r, g, b, a] = parts(style.backgroundColor);
        const back = [r, g, b].map((x, i) => x * a + behind[i] * (1 - a));
        const front = parts(style.color).slice(0, 3);
        const [low, high] = [light(front), light(back)].sort((x, y) => x - y);
        box.remove();
        return [`${place} ${name}`, (high + .05) / (low + .05)];
      });
    }""")
    # 4.5 是網頁無障礙標準（WCAG AA）對一般大小的字的要求。
    assert len(contrast) == 27
    assert {name: ratio for name, ratio in contrast if ratio < 4.5} == {}


def test_phone_tabs_come_back_to_the_same_place(show: Open) -> None:
    page = show(390)
    page.evaluate("scrollTo(0, 900)")
    page.click("#tabs [data-go=split]")
    page.click("#tabs [data-go=rank]")
    assert page.evaluate("scrollY") == 900
    # 停在排名時重新整理，也還在原本看到的地方。
    page.reload()
    page.wait_for_function("scrollY === 900")


def test_page_works_when_the_browser_cannot_save(show: Open) -> None:
    refuse = "{ get() { throw new DOMException('refused', 'SecurityError'); } }"
    page = show(
        390,
        script="for (const name of ['localStorage', 'sessionStorage']) "
        f"Object.defineProperty(window, name, {refuse});",
    )
    page.locator("#ranking .coin input").first.click()
    assert "不能存資料" in page.locator("#unsaved").inner_text()
    page.click("#tabs [data-go=mine]")
    assert page.locator("#tabs [aria-current]").get_attribute("data-go") == "mine"
    assert page.locator(".jar").count() == 1


def test_money_goes_to_owned_accounts_until_another_is_added(show: Open) -> None:
    page = show(1200, MINE)
    page.click("#calc-open")
    _calculate(page, "9", "0", "=")
    owned = set(page.locator(".jar h3").all_inner_texts())
    used = page.locator(".envelope .whose")
    assert used.count() and set(used.all_inner_texts()) <= owned
    assert page.locator("#split-homes").inner_text() == "不用開戶"
    page.locator(".extra").first.click()
    assert len(set(used.all_inner_texts()) - owned) == 1
    assert page.locator("#split-homes").inner_text() == "要開 1 家"


def _calculate(page: Any, *keys: str) -> None:
    for key in keys:
        page.click(f'[data-key="{key}"]')


def test_calculator_starts_over_after_equals_and_closes_with_escape(show: Open) -> None:
    page = show(1200)
    page.click("#calc-open")
    _calculate(page, "5", "0", "=", "8", "0")
    assert page.locator("#split-total").input_value() == "80"
    # 按「+」是接著算，不是重新輸入。
    _calculate(page, "=", "+", "5", "=")
    assert page.locator("#split-total").input_value() == "85"
    # 焦點在計算機外面時，按 Escape 也要收起來。
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Escape")
    assert not page.locator("#split").is_visible()


def test_calculator_says_when_the_interest_does_not_last(show: Open) -> None:
    page = show(390)
    page.click("#tabs [data-go=split]")
    # 網頁有自己的按鍵，不能再跳出手機的鍵盤蓋住。
    assert page.locator("#split-total").get_attribute("inputmode") == "none"
    _calculate(page, "5", "=")
    page.locator(".extra", has_text="元大").click()
    assert page.locator("#split-when").inner_text() == "第一個月約領"
    said = page.locator("#said").text_content()
    assert page.locator("#split-when").inner_text() in said


def test_calendar_bubble_stays_on_the_page(show: Open) -> None:
    page = show(390)
    page.click("#tabs [data-go=mine]")
    cells = page.locator("#agenda-days button.cell")
    assert cells.count() > 0
    for i in range(cells.count()):
        cells.nth(i).click()
        bubble = page.locator(".bubble")
        # 同一天很多家時，全部展開後也不能超出網頁頂端，不然捲不到。
        if (more := bubble.locator(".act")).count():
            more.click()
        assert _look(page) == []
        assert bubble.evaluate("x => x.getBoundingClientRect().top + scrollY") >= 0
        page.keyboard.press("Escape")
        assert bubble.count() == 0


def _split(page: Any, *keys: str) -> Any:
    """在手機的「分錢」輸入金額，回傳信封。"""
    page.click("#tabs [data-go=split]")
    page.click("#split-total")
    _calculate(page, *keys, "=")
    return page.locator(".envelope")


def _own(page: Any, *names: str) -> None:
    page.click("#split-pick")
    for name in names:
        page.locator(".spare", has_text=name).click()
    page.click("#split-pick")


def _earned(page: Any) -> int:
    text = page.locator("#split-earn").text_content()
    return 0 if text == "—" else int(text.replace(",", ""))


def test_tapping_adds_a_bank_and_pays_what_it_said(show: Open) -> None:
    page = show(390)
    envelopes = _split(page, "8", "0")
    # 沒有人說要開之前，不會先幫他開。
    assert envelopes.count() == 0
    for count in (1, 2, 3):
        before = _earned(page)
        extra = page.locator(".extra[aria-pressed=false]").first
        gain = int(extra.locator(".gain").inner_text().replace(",", ""))
        extra.click()
        assert envelopes.count() == count
        assert abs(_earned(page) - before - gain) <= 1
    # 信封只是結果，按了不會不見；要拿掉，就再按一次剛才加入的那一列。
    envelopes.first.locator(".seal").click()
    assert envelopes.count() == 3
    page.locator(".extra[aria-pressed=true]").first.click()
    assert envelopes.count() == 2


def test_what_was_tapped_stays_under_the_finger(show: Open) -> None:
    page = show(390)
    _split(page, "8", "0")
    page.locator(".extra").last.scroll_into_view_if_needed()
    for _ in range(2):
        extra = page.locator(".extra").nth(1)
        name = extra.locator("b").inner_text()
        extra.scroll_into_view_if_needed()
        before = extra.bounding_box()["y"]
        extra.click()
        tapped = page.locator(".extra", has_text=name)
        assert abs(tapped.bounding_box()["y"] - before) <= 2


def test_accounts_picked_as_owned_are_remembered(show: Open) -> None:
    page = show(390)
    envelopes = _split(page, "5")
    _own(page, "DAWHO")
    assert envelopes.count() == 1 and page.locator("#split-homes").inner_text() == "不用開戶"
    page.reload()
    page.click("#tabs [data-go=split]")
    have = page.locator(".have", has_text="DAWHO")
    assert envelopes.count() == 1 and have.get_attribute("aria-pressed") == "true"
    # 按錯了，再按一次就回到還沒選的那一堆。
    have.click()
    assert have.count() == 0 and envelopes.count() == 0


def test_account_in_the_pig_can_sit_out_this_time(show: Open) -> None:
    page = show(390, MINE)
    envelopes = _split(page, "5")
    have = page.locator(".have", has_text="元大")
    assert envelopes.filter(has_text="元大").count() == 1
    have.click()
    # 換金額也記得，因為看得到它沒有打勾。
    _split(page, "1", "0")
    assert have.get_attribute("aria-pressed") == "false"
    assert envelopes.filter(has_text="元大").count() == 0
    page.reload()
    page.click("#tabs [data-go=split]")
    assert have.get_attribute("aria-pressed") == "true"


def test_owned_accounts_left_empty_are_still_owned_afterwards(show: Open) -> None:
    page = show(390, MINE)
    _split(page, "5")
    before = set(page.locator("#split-haves .have").all_inner_texts())
    page.click("#split-apply")
    assert page.locator(".jar").count() < len(before)
    page.click("#tabs [data-go=split]")
    assert set(page.locator("#split-haves .have").all_inner_texts()) == before


def test_bank_that_is_owned_is_not_offered_as_a_new_one(show: Open) -> None:
    page = show(390)
    _split(page, "4", "0")
    extra = page.locator(".extra", has_text="DAWHO")
    page.click("#split-more-all")
    assert extra.count() == 1
    extra.click()
    # 決定要開以後，才發現自己早就有了。
    _own(page, "DAWHO")
    assert extra.count() == 0
    assert page.locator("#split-homes").inner_text() == "不用開戶"


def test_owned_account_without_money_can_be_counted_as_new(show: Open) -> None:
    page = show(390)
    envelopes = _split(page, "5")
    # 當舊戶時，New New Bank 的利率比較高，元大就分不到。
    _own(page, "元大", "New New Bank")
    yuanta = envelopes.filter(has_text="元大")
    assert "沒分到" in yuanta.inner_text()
    yuanta.locator(".who-am-i").click()
    assert "5萬" in yuanta.inner_text() and "新戶" in yuanta.inner_text()


def test_no_blank_band_under_the_pig_before_the_first_coin(show: Open) -> None:
    page = show(1200)
    blank = page.evaluate("""() => {
      const hero = document.querySelector(".hero");
      const bottom = node => node.getBoundingClientRect().bottom;
      return bottom(hero) - bottom(hero.firstElementChild);
    }""")
    assert blank <= 48


def test_calculator_label_and_jar_amount_cue_are_visible(show: Open) -> None:
    page = show(1200, MINE)
    label = page.locator("#calc-open span")
    assert label.is_visible() and label.inner_text() == "分錢"
    assert (
        page.locator(".jar .amount label").first.evaluate(
            "el => getComputedStyle(el).borderBottomStyle"
        )
        == "dotted"
    )
    page.click("#calc-open")
    assert not label.is_visible()


@pytest.mark.parametrize("width", [390, 1200])
def test_ranking_is_single_column_with_clear_rank_numbers(show: Open, width: int) -> None:
    page = show(width)
    ranks = page.locator("#ranking .bank .rank")
    assert ranks.count() == 20
    assert ranks.all_inner_texts()[:5] == ["1", "2", "3", "4", "5"]
    assert [ranks.nth(i).get_attribute("data-top") for i in range(4)] == ["1", "2", "3", None]
    # 每張卡片都在上一張下面，不會在兩欄之間留下空洞，閱讀順序也一目了然。
    boxes = page.locator("#ranking .bank").evaluate_all(
        "all => all.slice(0, 6).map(x => x.getBoundingClientRect())"
    )
    assert all(abs(box["left"] - boxes[0]["left"]) <= 1 for box in boxes)
    assert all(b["top"] >= a["bottom"] - 1 for a, b in zip(boxes, boxes[1:], strict=False))
    # 展開全部後，名次會一路連續排下去。
    page.click("#more-banks")
    all_ranks = page.locator("#ranking .bank .rank").all_inner_texts()
    assert all_ranks == [str(i) for i in range(1, len(all_ranks) + 1)]
    assert _look(page) == []
