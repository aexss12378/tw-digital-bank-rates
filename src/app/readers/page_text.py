from __future__ import annotations

from bs4 import BeautifulSoup


def page_text(html: str) -> str:
    """給 agent 讀的網頁文字，也是核對引用時比對的依據。"""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return soup.get_text("\n", strip=True)
