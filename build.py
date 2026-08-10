"""Capability を選択して PyInstaller 単一バイナリを作る。

例:
  python build.py -c core,network,routing
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from core import VERSION

PKG_DIR = Path(__file__).resolve().parent
CAPABILITIES_INIT = PKG_DIR / "capabilities" / "__init__.py"
BINARY_NAME = f"smolt-parser-linux-{VERSION}"

ALL_CAPABILITIES = ("core", "network", "routing", "firewall")

_CLASS_NAMES = {
    "core": "CoreCapability",
    "network": "NetworkCapability",
    "routing": "RoutingCapability",
    "firewall": "FirewallCapability",
}


def _parse_capabilities(raw: str | None) -> list[str]:
    if not raw:
        return list(ALL_CAPABILITIES)
    names = [part.strip() for part in raw.split(",") if part.strip()]
    unknown = [name for name in names if name not in ALL_CAPABILITIES]
    if unknown:
        raise SystemExit(
            f"不明な Capability: {', '.join(unknown)} "
            f"（候補: {', '.join(ALL_CAPABILITIES)}）"
        )
    return names


def _capability_import(name: str) -> str:
    class_name = _CLASS_NAMES[name]
    if name == "core":
        return f"from core.capability import {class_name}"
    return f"from .{name} import {class_name}"


def _write_enabled_registry(names: list[str], dest: Path) -> None:
    imports = "\n".join(_capability_import(name) for name in names)
    registry_entries = ",\n    ".join(
        f"{_CLASS_NAMES[name]}.name: {_CLASS_NAMES[name]}" for name in names
    )
    enabled_list = ", ".join(repr(name) for name in names)
    content = f'''"""Parser Capability レジストリ（build.py により生成）。"""

from core.base import ParserCapability
{imports}

_REGISTRY: dict[str, ParserCapability] = {{
    {registry_entries},
}}

ENABLED: list[str] | None = [{enabled_list}]


def available_capabilities() -> list[str]:
    if ENABLED is None:
        return list(_REGISTRY.keys())
    return [name for name in ENABLED if name in _REGISTRY]


def get_capability(name: str) -> ParserCapability:
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        known = ", ".join(_REGISTRY.keys())
        raise ValueError(f"不明な Capability: {{name!r}}（利用可能: {{known}}）") from exc


def resolve_capabilities(names: list[str] | None = None) -> list[ParserCapability]:
    if names is None:
        names = available_capabilities()
    return [get_capability(name) for name in names]
'''
    dest.write_text(content, encoding="utf-8")


def build(capabilities: list[str], *, dist_dir: Path) -> Path:
    original = CAPABILITIES_INIT.read_text(encoding="utf-8")
    work = Path(tempfile.mkdtemp(prefix="smolt-parser-build-"))
    try:
        _write_enabled_registry(capabilities, CAPABILITIES_INIT)

        entry = work / "entry.py"
        entry.write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(PKG_DIR)!r})\n"
            "import importlib.util\n"
            f"_spec = importlib.util.spec_from_file_location(\n"
            f"    '_smolt_parser_linux_main', {str(PKG_DIR / '__main__.py')!r}\n"
            f")\n"
            "_mod = importlib.util.module_from_spec(_spec)\n"
            "assert _spec.loader is not None\n"
            "_spec.loader.exec_module(_mod)\n"
            "raise SystemExit(_mod.main())\n",
            encoding="utf-8",
        )

        hidden = []
        for name in capabilities:
            if name == "core":
                hidden.append("--hidden-import=core.capability")
            else:
                hidden.append(f"--hidden-import=capabilities.{name}")
        dist_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--name",
            BINARY_NAME,
            "--distpath",
            str(dist_dir),
            "--workpath",
            str(work / "work"),
            "--specpath",
            str(work),
            "--paths",
            str(PKG_DIR),
            "--clean",
            "--noconfirm",
            *hidden,
            "--hidden-import=core",
            "--hidden-import=core.archive",
            "--hidden-import=core.base",
            "--hidden-import=core.collect",
            "--hidden-import=core.config",
            "--hidden-import=core.machineid",
            "--hidden-import=capabilities",
            "--hidden-import=yaml",
            str(entry),
        ]
        subprocess.run(cmd, check=True)
        return dist_dir / BINARY_NAME
    finally:
        CAPABILITIES_INIT.write_text(original, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="選択 Capability だけで smolt-parser-linux 単一バイナリをビルドする"
    )
    parser.add_argument(
        "-c",
        "--capabilities",
        help="カンマ区切り（未指定時はすべて）",
    )
    parser.add_argument(
        "--dist",
        type=Path,
        default=Path("dist"),
        help="出力ディレクトリ（default: dist）",
    )
    args = parser.parse_args(argv)
    names = _parse_capabilities(args.capabilities)
    out = build(names, dist_dir=args.dist)
    print(f"built: {out}")
    print(f"capabilities: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
