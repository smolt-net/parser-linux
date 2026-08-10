"""選択した Capability を順に実行し、成果物とメタデータを返す。"""

from pathlib import Path
from typing import Any

from capabilities import resolve_capabilities
from capabilities.base import ParserCapability


def collect(
    dir_path: Path,
    capabilities: list[str] | None = None,
    *,
    capability_objs: list[ParserCapability] | None = None,
) -> list[dict[str, Any]]:
    """
    dir_path に各 Capability の成果物を書き、parser-config 用メタデータ一覧を返す。

    capability_objs を渡すとレジストリを介さず実行できる（テスト用）。
    """
    caps = capability_objs if capability_objs is not None else resolve_capabilities(capabilities)
    metadata: list[dict[str, Any]] = []
    for capability in caps:
        result = capability.collect(dir_path)
        if result is not None:
            metadata.append(result)
    return metadata
