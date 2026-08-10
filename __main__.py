"""Linux Parser 実行エントリ。

ホスト上（root 想定）で Capability を収集し .smolt を出力する。

例:
  python __main__.py
  python __main__.py --list
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from capabilities import available_capabilities
from core import VERSION
from core.archive import create_smolt
from core.collect import collect
from core.config import write_parser_config
from core.machineid import read_machine_id


def run(*, output_dir: Path | None = None) -> Path:
    machine_id = read_machine_id()
    tmp_dir = Path(tempfile.mkdtemp(prefix="smolt-parser-linux-"))
    try:
        metadata = collect(tmp_dir)
        write_parser_config(tmp_dir, metadata)
        out_dir = output_dir or Path.cwd()
        out_path = out_dir / f"parser-linux-{VERSION}-{machine_id}.smolt"
        create_smolt(tmp_dir, out_path)
        return out_path
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Linux Parser: Capability を収集して .smolt を出力する"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="バイナリに含まれる Capability を表示して終了",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=None,
        help="出力ディレクトリ（未指定時はカレント）",
    )
    args = parser.parse_args(argv)

    if args.list:
        for name in available_capabilities():
            print(name)
        return 0

    try:
        out_path = run(output_dir=args.output_dir)
    except Exception as exc:  # noqa: BLE001 - CLI 境界でまとめて表示
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
