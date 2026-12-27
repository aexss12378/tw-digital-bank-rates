import os

import pytest


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    # scripts/check.sh 會設定 NO_SKIP：少裝工具而跳過的測試，要當成沒過。
    if report.skipped and os.environ.get("NO_SKIP"):
        report.outcome = "failed"
