from __future__ import annotations

from collections import Counter

from app.models import ChangeEvent


def build_change_summary(events: list[ChangeEvent]) -> str:
    if not events:
        return "## 變更摘要\n\n本次未偵測到差異。"

    counts = Counter(event.change_type.value for event in events)
    lines = ["## 變更摘要", ""]
    for change_type, count in sorted(counts.items()):
        lines.append(f"- `{change_type}`: {count}")

    lines.append("")
    lines.append("## 事件明細（前 20 筆）")
    lines.append("")
    for event in events[:20]:
        lines.append(
            f"- `{event.change_type.value}` `{event.offer_id}` "
            f"(review_required={str(event.review_required).lower()})"
        )
    return "\n".join(lines)
