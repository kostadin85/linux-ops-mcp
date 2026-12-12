"""The only place that starts processes.

Commands are always passed as an argument list and never through a shell, so a
value that reaches a command line can never be interpreted as shell syntax.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

DEFAULT_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class Result:
    code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.code == 0


def run(args: list[str], timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Result:
    """Run a command without a shell and return its exit code and output."""
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return Result(127, "", f"command not found: {args[0]}")
    except subprocess.TimeoutExpired:
        return Result(124, "", f"timed out after {timeout:g}s: {' '.join(args)}")
    return Result(proc.returncode, proc.stdout, proc.stderr)
