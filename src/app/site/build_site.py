from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from shutil import copy2
from typing import TypedDict
from zoneinfo import ZoneInfo

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from jinja2 import Environment, FileSystemLoader

from app.config import CoinRates
from app.models import (
    AudienceType,
    ChangesPayload,
    DashboardPayload,
    NormalizedOffer,
    OfferStatus,
    RateTier,
    sort_offers,
)
from app.readers.reading import BenefitEnds, BenefitStarts
from app.tags import OfferTag, tags_of

SITE_DIR = Path(__file__).parent
# 各銀行官網的圖示，檔名就是 bank_id；沒有圖示的銀行改顯示帳戶名稱的第一個字。
ICONS_DIR = SITE_DIR / "icons"
FONTS_DIR = SITE_DIR / "fonts"
FONT_NAME = "Huninn-Regular.ttf"


TAIPEI = ZoneInfo("Asia/Taipei")


# 給網頁程式用的資料。改了欄位，跑檢查時會更新 page-data.d.ts，網頁程式用錯欄位就過不了。
class PageTier(TypedDict):
    rate: float
    up_to: int | None


class PageOffer(TypedDict):
    id: str
    label: str | None
    audience: AudienceType
    tiers: list[PageTier]
    start: str | None
    end: str | None
    join_by: str | None
    restricted: bool
    days: int | None
    starts: BenefitStarts | None
    ends: BenefitEnds | None
    unclear: str | None
    period: str | None
    need: int | None
    rule: str | None
    tasks: list[str]
    review: bool
    tags: list[OfferTag]
    url: str
    quote: str | None
    checked: str
    calendar: str | None


class PageBank(TypedDict):
    id: str
    name: str
    account: str
    own_name: bool
    icon: str | None
    kept: str | None
    offers: list[PageOffer]


# 前後兩期合併時可以不同的欄位；其他的（包括以後新加的）都要一樣才合併。
MAY_DIFFER = {
    *("id", "label", "start", "end", "join_by", "calendar"),
    *("period", "rule", "tasks", "review", "tags", "url", "quote", "checked"),
}


def _calendar_name(offer_id: str) -> str:
    return offer_id.replace(":", "-") + ".ics"


def _calendar(offer: NormalizedOffer, bank_name: str, generated_at: datetime) -> str:
    """到期日的全天行程，並在 7 天前的早上 9 點提醒。"""

    def escape(text: str) -> str:
        for char in "\\;,":
            text = text.replace(char, "\\" + char)
        return text.replace("\n", "\\n")

    def fold(line: str) -> str:
        # iCalendar 規定每行最多 75 bytes，續行以空白開頭。
        parts, current = [], ""
        for char in line:
            if len((current + char).encode()) > 74:
                parts.append(current)
                current = ""
            current += char
        return "\r\n ".join([*parts, current])

    end, headline = offer.promo_end_date, offer.headline_rate
    assert end is not None and headline is not None
    title = f"{bank_name} {offer.account_name} {round(headline, 3):g}% 活存優惠到期"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//tw-digital-account-rates//ZH",
        "BEGIN:VEVENT",
        f"UID:{_calendar_name(offer.offer_id)}@tw-digital-account-rates",
        f"DTSTAMP:{generated_at.astimezone(ZoneInfo('UTC')):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{end:%Y%m%d}",
        f"DTEND;VALUE=DATE:{end + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{escape(title)}",
        f"DESCRIPTION:{escape('到期日可能變動，請以官網為準：' + offer.source_url)}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{escape(title)}",
        "TRIGGER:-P6DT15H",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


def _join_periods(offers: list[PageOffer]) -> list[PageOffer]:
    """同一種客戶、同樣利率的前後兩期剛好接上時，合併成一個一直領到後一期的方案。

    前一期有加入期限時不合併，否則會把來不及加入的條件當成現在能用的。
    """
    joined: list[PageOffer] = []
    alike = PageOffer.__annotations__.keys() - MAY_DIFFER
    for offer in sorted(offers, key=lambda o: o["start"] or ""):
        for earlier in joined:
            if (
                earlier["end"]
                and not earlier["join_by"]
                and offer["start"]
                and date.fromisoformat(offer["start"]) - date.fromisoformat(earlier["end"])
                == timedelta(days=1)
                and {key: earlier.get(key) for key in alike}
                == {key: offer.get(key) for key in alike}
            ):
                for field in ("end", "join_by", "calendar", "url", "quote"):
                    earlier[field] = offer[field]
                earlier["review"] = earlier["review"] or offer["review"]
                earlier["tags"] = tags_of(
                    earlier["audience"],
                    earlier["tasks"],
                    restricted=earlier["restricted"],
                    review=earlier["review"],
                )
                break
        else:
            joined.append(offer.copy())
    return sorted(joined, key=lambda o: -max(tier["rate"] for tier in o["tiers"]))


def _short_name(account_name: str) -> str:
    """整頁都是數位帳戶，「富邦數位帳戶」寫成「富邦」就好。"""
    return account_name.removesuffix("數位帳戶") or account_name


def _page_data(
    offers: list[NormalizedOffer], bank_names: dict[str, str], icons: dict[str, str]
) -> list[PageBank]:
    """給網頁程式用的資料。排名、分區與是否到期由瀏覽器依當天日期計算（見 logic.js）。"""
    banks: dict[str, PageBank] = {}
    for offer in sort_offers(offers):
        if offer.headline_rate is None:
            continue
        bank = banks.setdefault(
            offer.bank_id,
            {
                "id": offer.bank_id,
                "name": bank_names.get(offer.bank_id, offer.bank_id),
                "account": _short_name(offer.account_name),
                # 帳戶沒有自己的名字時，不必再寫一次銀行。
                "own_name": _short_name(offer.account_name) == offer.account_name,
                "icon": icons.get(offer.bank_id),
                "kept": None,
                "offers": [],
            },
        )
        # 舊資料沒有分段，用單一利率和上限補成一段。
        tiers = offer.tiers or [RateTier(rate=offer.headline_rate, up_to=offer.promo_cap_amount)]
        start, end = offer.promo_start_date, offer.promo_end_date
        tasks = offer.task_summary.split("；") if offer.task_summary else []
        review = offer.status == OfferStatus.manual_required
        bank["offers"].append(
            {
                "id": offer.offer_id,
                "label": offer.offer_label,
                "audience": offer.audience_type,
                "tiers": [{"rate": tier.rate, "up_to": tier.up_to} for tier in tiers],
                "start": start.isoformat() if start else None,
                "end": end.isoformat() if end else None,
                "join_by": offer.join_by.isoformat() if offer.join_by else None,
                "restricted": offer.restricted,
                "days": offer.benefit_days,
                "starts": BenefitStarts(offer.benefit_starts) if offer.benefit_starts else None,
                "ends": BenefitEnds(offer.benefit_ends) if offer.benefit_ends else None,
                "unclear": offer.unclear,
                "period": offer.benefit_period,
                "need": offer.min_balance,
                "rule": offer.eligibility,
                "tasks": tasks,
                "review": review,
                "tags": tags_of(
                    offer.audience_type, tasks, restricted=offer.restricted, review=review
                ),
                "url": offer.source_url,
                "quote": offer.source_quote,
                "checked": f"{offer.source_fetched_at.astimezone(TAIPEI):%Y-%m-%d}",
                "calendar": f"calendar/{_calendar_name(offer.offer_id)}" if end else None,
            }
        )
    for bank in banks.values():
        bank["offers"] = _join_periods(bank["offers"])
    return list(banks.values())


def _write_font(page: str, folder: Path) -> None:
    """完整字體有 4.5 MB，瀏覽器要全部放進記憶體，所以只留網頁用得到的字。"""
    folder.mkdir(exist_ok=True)
    copy2(FONTS_DIR / "OFL.txt", folder / "OFL.txt")
    options = Options()
    options.layout_features = ["*"]
    with TTFont(FONTS_DIR / FONT_NAME) as font:
        subsetter = Subsetter(options)
        subsetter.populate(unicodes={*range(0x20, 0x7F), *map(ord, page)})
        subsetter.subset(font)
        font.save(folder / FONT_NAME)


def build_site(
    data_dir: Path,
    docs_dir: Path,
    bank_names: dict[str, str] | None = None,
    coin_rates: CoinRates | None = None,
    online: bool = False,
) -> Path:
    latest_path = data_dir / "latest.json"
    changes_path = data_dir / "changes.json"
    if not latest_path.exists():
        raise FileNotFoundError(f"Missing {latest_path}")
    dashboard = DashboardPayload.model_validate_json(latest_path.read_text(encoding="utf-8"))
    names = bank_names or {}

    docs_data_dir = docs_dir / "data"
    docs_icons_dir = docs_dir / "icons"
    docs_data_dir.mkdir(parents=True, exist_ok=True)
    docs_icons_dir.mkdir(exist_ok=True)
    copy2(SITE_DIR / "tab-icon.svg", docs_dir / "tab-icon.svg")

    icons: dict[str, str] = {}
    for path in ICONS_DIR.iterdir():
        if path.suffix in {".png", ".svg"}:
            icons[path.stem] = path.name
            copy2(path, docs_icons_dir / path.name)

    env = Environment(
        loader=FileSystemLoader(SITE_DIR),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    calendar_dir = docs_dir / "calendar"
    calendar_dir.mkdir(exist_ok=True)
    for offer in dashboard.offers:
        if offer.promo_end_date and offer.headline_rate is not None:
            text = _calendar(offer, names.get(offer.bank_id, offer.bank_id), dashboard.generated_at)
            path = calendar_dir / _calendar_name(offer.offer_id)
            path.write_text(text, encoding="utf-8", newline="")

    page_data = _page_data(dashboard.offers, names, icons)
    rated = {bank["id"] for bank in page_data}
    missing = dict.fromkeys(o.bank_id for o in dashboard.offers if o.bank_id not in rated)
    # 寫抓網頁的日子，不是整理資料的日子。沿用舊資料的那幾家，日期寫在自己的卡片上。
    fetched = [offer.source_fetched_at for offer in dashboard.offers]
    updated_at = max(fetched, default=dashboard.generated_at).astimezone(TAIPEI)
    for bank in page_data:
        checked = min(offer["checked"] for offer in bank["offers"])
        is_old = updated_at.date() - date.fromisoformat(checked) > timedelta(days=1)
        bank["kept"] = checked if is_old else None
    index_path = docs_dir / "index.html"
    index_path.write_text(
        env.get_template("page.html.j2").render(
            page_data=page_data,
            missing_names=[names.get(bank_id, bank_id) for bank_id in missing],
            coin_rates={k: f"{v:g}" for k, v in (coin_rates or CoinRates())},
            updated_at=updated_at.strftime("%Y/%m/%d"),
            online=online,
        ),
        encoding="utf-8",
    )

    _write_font(index_path.read_text(encoding="utf-8"), docs_dir / "fonts")

    copy2(latest_path, docs_data_dir / "latest.json")
    if changes_path.exists():
        copy2(changes_path, docs_data_dir / "changes.json")
    else:
        empty = ChangesPayload(generated_at=dashboard.generated_at)
        (docs_data_dir / "changes.json").write_text(
            json.dumps(empty.model_dump(mode="json"), ensure_ascii=False), encoding="utf-8"
        )
    return index_path
