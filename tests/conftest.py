from __future__ import annotations

import pytest

from linux_ops_mcp import runner


class FakeRunner:
    """Records every command and answers from a table keyed by the command's first words."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.responses: dict[tuple[str, ...], runner.Result] = {}

    def on(self, *prefix: str, code: int = 0, stdout: str = "", stderr: str = "") -> None:
        self.responses[prefix] = runner.Result(code, stdout, stderr)

    def __call__(self, args: list[str], timeout: float = runner.DEFAULT_TIMEOUT_SECONDS) -> runner.Result:
        assert isinstance(args, list), "commands must be argument lists, never shell strings"
        self.calls.append(args)
        for size in range(len(args), 0, -1):
            hit = self.responses.get(tuple(args[:size]))
            if hit is not None:
                return hit
        return runner.Result(1, "", f"unexpected command: {args}")


@pytest.fixture
def fake_run(monkeypatch: pytest.MonkeyPatch) -> FakeRunner:
    fake = FakeRunner()
    monkeypatch.setattr(runner, "run", fake)
    return fake


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.delenv("LINUX_OPS_RESTARTABLE", raising=False)
    monkeypatch.setenv("LINUX_OPS_AUDIT_LOG", str(tmp_path / "audit.log"))
