import pytest

from app.models import AudienceType
from app.tags import OfferTag, tags_of


def _tags(audience: str = "unclear", *tasks: str, **extra: bool) -> list[str]:
    flags = {"restricted": False, "review": False} | extra
    return list(tags_of(AudienceType(audience), list(tasks), **flags))


@pytest.mark.parametrize(
    "tasks, needed",
    [
        ([], False),
        (["線上開立e財寶"], False),
        (["開立Richart優利子帳戶", "把錢轉入優利子帳戶"], False),
        (["開立口袋帳戶", "把錢存入口袋帳戶"], False),
        (["推薦至少1位新戶完成開戶"], True),
        (["以下 6 選 1", "他行單筆轉入2萬元"], True),
        (["綁定為臺幣證券交割戶"], True),
        # 上海商銀：不做也有這個利率，做了只是額度從 20 萬變 30 萬。
        (["線上開立數位帳戶", "選做：登入App並扣卡費，額度到30萬"], False),
        (["加碼至30萬(選做)：登入網銀或APP"], False),
        (["推薦至少1位新戶完成開戶", "選做：推薦越多額度越大"], True),
    ],
)
def test_task_is_anything_more_than_opening_the_account(tasks: list[str], needed: bool) -> None:
    assert _tags("unclear", *tasks) == (["task"] if needed else [])


def test_audience_is_written_as_who_can_use_it() -> None:
    # 新舊戶都能用的，用哪一個標籤篩選都找得到；不知道給誰的，兩個都不寫。
    assert {audience: _tags(audience) for audience in AudienceType} == {
        "new": ["new"],
        "existing": ["existing"],
        "all": ["new", "existing"],
        "unclear": [],
    }


def test_tags_are_always_in_the_same_order() -> None:
    assert _tags("all", "刷卡", restricted=True, review=True) == list(OfferTag)
