"""驗證利率核對失敗時，仍保留資料並通知 GitHub Actions。"""

import os
import subprocess
import tarfile
from pathlib import Path

import pytest
import yaml


@pytest.mark.parametrize("finish_status", [0, 1])
def test_publish_check_records_finish_failure(tmp_path: Path, finish_status: int) -> None:
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/update.yml"
    steps = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]["publish"]["steps"]
    check = next(step["run"] for step in steps if step.get("id") == "check")

    # 用假 uv 和 save_data，執行真正的 workflow shell，不讀銀行或發布網頁。
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(
        "#!/bin/bash\n"
        'if [ "$FINISH_STATUS" -ne 0 ]; then echo "[warning] test"; fi\n'
        'exit "$FINISH_STATUS"\n',
        encoding="utf-8",
    )
    uv.chmod(0o755)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    save = scripts / "save_data.sh"
    save.write_text("#!/bin/bash\ntouch saved\n", encoding="utf-8")
    save.chmod(0o755)
    with tarfile.open(tmp_path / "read.tar", "w"):
        pass
    output = tmp_path / "output"
    summary = tmp_path / "summary"
    env = os.environ | {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FINISH_STATUS": str(finish_status),
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
    }

    # GitHub 的預設 shell 是 bash -e，沒有自動啟用 pipefail。
    subprocess.run(["bash", "-e", "-c", check], cwd=tmp_path, env=env, check=True)
    assert (tmp_path / "saved").exists()
    assert (tmp_path / "finish.txt").exists()
    if finish_status:
        assert output.read_text(encoding="utf-8") == "problems=true\n"
        assert "[warning] test" in summary.read_text(encoding="utf-8")
    else:
        assert not output.exists()


def test_workflows_enable_uv_cache_and_avoid_duplicate_main_runs() -> None:
    workflows_dir = Path(__file__).resolve().parents[1] / ".github/workflows"
    test_wf = yaml.safe_load((workflows_dir / "test.yml").read_text(encoding="utf-8"))
    update_wf = yaml.safe_load((workflows_dir / "update.yml").read_text(encoding="utf-8"))

    # test.yml 在 PR 和被 update.yml 呼叫時執行，不重複監聽 push 到 main。
    test_triggers = test_wf.get("on", test_wf.get(True))
    assert "pull_request" in test_triggers
    assert "workflow_call" in test_triggers
    assert "push" not in test_triggers

    # update.yml 發布前仍必須先通過 test.yml。
    assert update_wf["jobs"]["check"]["uses"] == "./.github/workflows/test.yml"
    assert "check" in update_wf["jobs"]["publish"]["needs"]

    # 所有 setup-uv 步驟都要開啟快取。
    for wf in (test_wf, update_wf):
        for job in wf["jobs"].values():
            for step in job.get("steps", []):
                uses = step.get("uses", "")
                if uses.startswith("astral-sh/setup-uv@"):
                    assert step.get("with", {}).get("enable-cache") is True
