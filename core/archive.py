"""一時ディレクトリの内容を .smolt (zip) に固める。"""

import zipfile
from pathlib import Path


def create_smolt(source_dir: Path, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(source_dir.iterdir()):
            if path.is_file():
                zf.write(path, arcname=path.name)
