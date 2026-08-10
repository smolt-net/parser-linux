"""Parser Capability の共通インターフェース。"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ParserCapability(Protocol):
    name: str
    artifact: str
    format: str
    command: list[str]

    def collect(self, dir_path: Path) -> dict:
        """成果物を dir_path に書き、parser-config 用メタデータを返す。"""
        ...


@dataclass(frozen=True)
class CommandCapability:
    """外部コマンドの stdout を成果物として保存する Capability。"""

    name: str
    artifact: str
    command: list[str]
    format: str = "json"

    def collect(self, dir_path: Path) -> dict:
        raw = _run_command(self.command)
        output_path = dir_path / self.artifact
        if self.format == "json":
            output_path.write_text(_pretty_json(raw), encoding="utf-8")
        else:
            output_path.write_bytes(raw if isinstance(raw, bytes) else raw.encode())
        return {
            "name": self.name,
            "artifact": self.artifact,
            "format": self.format,
            "command": " ".join(self.command),
        }


def _subprocess_env() -> dict[str, str]:
    """PyInstaller が付ける LD_LIBRARY_PATH を子プロセスに渡さない。

    同梱 lib が hostnamectl / ip 等のシステムコマンドに使われると OpenSSL 等で失敗する。
    """
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    return env


def _run_command(command: list[str]) -> bytes:
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        env=_subprocess_env(),
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        joined = " ".join(command)
        detail = f": {stderr}" if stderr else ""
        raise RuntimeError(f"{joined} failed (exit {result.returncode}){detail}")
    return result.stdout


def _pretty_json(raw: bytes) -> str:
    data = json.loads(raw.decode("utf-8"))
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def write_artifact_bytes(dir_path: Path, artifact: str, content: bytes) -> Path:
    """テスト用: コマンドを走らせずに成果物を置く。"""
    path = dir_path / artifact
    path.write_bytes(content)
    return path
