"""優惠的標籤：固定的代碼，篩選時用；要給人看的字由網頁決定。

只放看優惠本身就能決定的。跟今天日期有關的（快到期、還沒開始）由網頁當天算。
"""

from __future__ import annotations

import re
from enum import StrEnum

from app.models import AudienceType


class OfferTag(StrEnum):
    # 新戶、舊戶能不能用；都能用的兩個都有，官網沒寫清楚給誰的都沒有。
    new = "new"
    existing = "existing"
    # 除了開戶和把錢放進指定的地方，還要多做事才拿得到利率。
    task = "task"
    # 只有特定年齡、收入或身分的人能用。
    restricted = "restricted"
    # 還沒和官網核對過，要人工確認。
    review = "review"


JUST_OPENING = re.compile(r"開立|開戶|會員$|存入口袋|轉入.*子帳戶$")


def _is_extra_work(task: str) -> bool:
    # 「選做：……」不做也拿得到利率，做了只是額度比較高。
    if "選做" in task:
        return False
    return "推薦" in task or not JUST_OPENING.search(task)


def tags_of(
    audience: AudienceType, tasks: list[str], *, restricted: bool, review: bool
) -> list[OfferTag]:
    has = {
        OfferTag.new: audience in (AudienceType.new, AudienceType.all),
        OfferTag.existing: audience in (AudienceType.existing, AudienceType.all),
        OfferTag.task: any(map(_is_extra_work, tasks)),
        OfferTag.restricted: restricted,
        OfferTag.review: review,
    }
    return [tag for tag in OfferTag if has[tag]]
