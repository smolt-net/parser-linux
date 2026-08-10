"""machine-id 取得（Go 版と同順）。"""

from pathlib import Path

MACHINE_ID_PATHS = (
    Path("/etc/machine-id"),
    Path("/var/lib/dbus/machine-id"),
)


def read_machine_id() -> str:
    last_error: Exception | None = None
    for path in MACHINE_ID_PATHS:
        try:
            machine_id = path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            last_error = exc
            continue
        if machine_id:
            return machine_id
    if last_error is not None:
        raise last_error
    raise FileNotFoundError("machine-id not found")
