"""parser-config.yaml（何を拾ったかの整理 YAML）を書き出す。"""

from pathlib import Path
from typing import Any

import yaml

from __init__ import VERSION


def write_parser_config(
    dir_path: Path,
    capabilities: list[dict[str, Any]],
    *,
    version: str = VERSION,
) -> Path:
    content = {
        "version": version,
        "os": "linux",
        "capabilities": capabilities,
    }
    path = dir_path / "parser-config.yaml"
    path.write_text(
        yaml.safe_dump(content, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path
