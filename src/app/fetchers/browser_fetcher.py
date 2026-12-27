from __future__ import annotations


class BrowserUnavailable(Exception):
    """這台電腦沒有裝 Playwright（操作瀏覽器的套件）或 Chrome。"""


def read_page_text(url: str, expected: str | None = None, timeout_seconds: float = 30.0) -> str:
    """用電腦上真正的 Chrome 打開網頁，等預期的字出現，回傳畫面上的文字。

    不改瀏覽器的識別資料，也不處理真人檢查；網站不接受就不讀。
    """
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise BrowserUnavailable("沒有裝 Playwright") from exc

    timeout = timeout_seconds * 1000
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except Error as exc:
            raise BrowserUnavailable("找不到 Chrome") from exc
        try:
            page = browser.new_page(locale="zh-TW")
            page.goto(url, timeout=timeout)
            if expected:
                page.wait_for_function(
                    "word => document.body.innerText.includes(word)", arg=expected, timeout=timeout
                )
            return str(page.evaluate("document.body.innerText"))
        finally:
            browser.close()
