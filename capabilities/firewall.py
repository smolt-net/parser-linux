"""Firewall Capability: systemctl で FW を判定し、設定を firewall.json にまとめる。"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# systemctl に登録されている FW サービス（unit → 論理名）
KNOWN_FIREWALLS: dict[str, str] = {
    "firewalld.service": "firewalld",
    "ufw.service": "ufw",
    "nftables.service": "nftables",
    "iptables.service": "iptables",
}


@dataclass(frozen=True)
class _CmdResult:
    ok: bool
    stdout: str = ""
    stderr: str = ""
    returncode: int = 0
    error: str = ""


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    return env


def _run_capture(command: list[str]) -> _CmdResult:
    """コマンド結果を成功/失敗どちらも残せる形で返す。"""
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            env=_subprocess_env(),
        )
    except FileNotFoundError:
        return _CmdResult(ok=False, error=f"command not found: {command[0]}")
    except OSError as exc:
        return _CmdResult(ok=False, error=str(exc))

    stdout = result.stdout.strip()
    stderr = result.stderr.strip()
    if result.returncode != 0:
        return _CmdResult(
            ok=False,
            stdout=stdout,
            stderr=stderr,
            returncode=result.returncode,
        )
    return _CmdResult(ok=True, stdout=stdout, stderr=stderr, returncode=0)


def _run_optional(command: list[str]) -> str | None:
    result = _run_capture(command)
    if not result.ok:
        return None
    return result.stdout


def _record_probe_error(
    config: dict[str, Any],
    command: list[str],
    result: _CmdResult,
) -> None:
    entry: dict[str, Any] = {
        "command": command,
        "returncode": result.returncode,
    }
    if result.stderr:
        entry["stderr"] = result.stderr
    if result.error:
        entry["error"] = result.error
    elif result.stdout and not result.stderr:
        # 一部コマンドは失敗理由を stdout に出す
        entry["stdout"] = result.stdout
    config.setdefault("probe_errors", []).append(entry)


def _apply_probe_error_note(config: dict[str, Any]) -> None:
    """plugin が読む note にも、probe 失敗の要約を載せる。"""
    errors = config.get("probe_errors")
    if not errors:
        return

    parts: list[str] = []
    for err in errors:
        command = err.get("command") or []
        cmd = " ".join(command) if isinstance(command, list) else str(command)
        if err.get("error"):
            parts.append(f"{cmd}: {err['error']}")
        elif err.get("stderr"):
            parts.append(f"{cmd}: exit {err['returncode']} ({err['stderr']})")
        else:
            parts.append(f"{cmd}: exit {err['returncode']}")
    summary = f"probe failed: {'; '.join(parts)}"
    existing = config.get("note")
    config["note"] = f"{existing}; {summary}" if existing else summary


def _inactive_note(*, enabled: bool, active: bool) -> str | None:
    if active:
        return None
    if enabled:
        return "enabled but not active"
    return "registered but not enabled"


def _parse_systemctl_show(output: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key] = value
    return result


def _unit_properties(unit: str) -> dict[str, str]:
    props = (
        "LoadState",
        "ActiveState",
        "UnitFileState",
        "SubState",
        "Description",
    )
    output = _run_optional(
        [
            "systemctl",
            "show",
            unit,
            f"--property={','.join(props)}",
            "--no-pager",
        ]
    )
    if not output:
        return {}
    return _parse_systemctl_show(output)


def _discover_firewall_units() -> list[tuple[str, str, dict[str, str]]]:
    """KNOWN_FIREWALLS を1つずつ systemctl show し、登録されている unit を返す。"""
    discovered: list[tuple[str, str, dict[str, str]]] = []
    for unit, backend in KNOWN_FIREWALLS.items():
        props = _unit_properties(unit)
        load_state = props.get("LoadState", "")
        if load_state in ("", "not-found"):
            continue
        if props.get("UnitFileState") == "masked":
            continue
        discovered.append((unit, backend, props))
    return discovered


def _is_enabled(unit_file_state: str) -> bool:
    return unit_file_state in {"enabled", "enabled-runtime", "static", "linked"}


def _is_active(active_state: str) -> bool:
    return active_state == "active"


def _collect_firewalld(*, enabled: bool, active: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"backend": "firewalld"}
    note = _inactive_note(enabled=enabled, active=active)
    if note:
        config["note"] = note

    if active:
        default_zone = _run_capture(["firewall-cmd", "--get-default-zone"])
        if default_zone.ok:
            config["default_zone"] = default_zone.stdout
        else:
            _record_probe_error(
                config, ["firewall-cmd", "--get-default-zone"], default_zone
            )

        zones = _run_capture(["firewall-cmd", "--list-all-zones"])
        if zones.ok:
            if zones.stdout:
                config["zones_raw"] = zones.stdout
        else:
            _record_probe_error(
                config, ["firewall-cmd", "--list-all-zones"], zones
            )

    status = _run_capture(["systemctl", "status", "firewalld.service", "--no-pager"])
    if status.ok:
        config["status"] = status.stdout
    # status 失敗は本丸の設定取得ではないので probe_errors には載せない

    _apply_probe_error_note(config)
    return config


def _collect_ufw(*, enabled: bool, active: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"backend": "ufw"}
    note = _inactive_note(enabled=enabled, active=active)
    if note:
        config["note"] = note

    status = _run_capture(["ufw", "status", "verbose"])
    if status.ok:
        if status.stdout:
            config["status_verbose"] = status.stdout
    else:
        _record_probe_error(config, ["ufw", "status", "verbose"], status)

    service_status = _run_capture(
        ["systemctl", "status", "ufw.service", "--no-pager"]
    )
    if service_status.ok:
        config["service_status"] = service_status.stdout

    _apply_probe_error_note(config)
    return config


def _collect_nftables(*, enabled: bool, active: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"backend": "nftables"}
    note = _inactive_note(enabled=enabled, active=active)
    if note:
        config["note"] = note

    ruleset = _run_capture(["nft", "list", "ruleset"])
    if ruleset.ok:
        if ruleset.stdout:
            config["ruleset"] = ruleset.stdout
    else:
        _record_probe_error(config, ["nft", "list", "ruleset"], ruleset)

    service_status = _run_capture(
        ["systemctl", "status", "nftables.service", "--no-pager"]
    )
    if service_status.ok:
        config["service_status"] = service_status.stdout

    _apply_probe_error_note(config)
    return config


def _collect_iptables(*, enabled: bool, active: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"backend": "iptables"}
    note = _inactive_note(enabled=enabled, active=active)
    if note:
        config["note"] = note

    save = _run_capture(["iptables-save"])
    if save.ok:
        if save.stdout:
            config["iptables_save"] = save.stdout
    else:
        _record_probe_error(config, ["iptables-save"], save)

    service_status = _run_capture(
        ["systemctl", "status", "iptables.service", "--no-pager"]
    )
    if service_status.ok:
        config["service_status"] = service_status.stdout

    _apply_probe_error_note(config)
    return config


_COLLECTORS = {
    "firewalld": _collect_firewalld,
    "ufw": _collect_ufw,
    "nftables": _collect_nftables,
    "iptables": _collect_iptables,
}


def _build_firewall_report() -> dict[str, Any] | None:
    discovered = _discover_firewall_units()
    if not discovered:
        return None

    firewalls: list[dict[str, Any]] = []
    for unit, backend, props in discovered:
        unit_file_state = props.get("UnitFileState", "unknown")
        active_state = props.get("ActiveState", "unknown")
        enabled = _is_enabled(unit_file_state)
        active = _is_active(active_state)

        collector = _COLLECTORS[backend]
        entry: dict[str, Any] = {
            "name": backend,
            "unit": unit,
            "load_state": props.get("LoadState", ""),
            "active_state": active_state,
            "unit_file_state": unit_file_state,
            "sub_state": props.get("SubState", ""),
            "description": props.get("Description", ""),
            "enabled": enabled,
            "active": active,
            "config": collector(enabled=enabled, active=active),
        }
        firewalls.append(entry)

    return {"detected": True, "firewalls": firewalls}


@dataclass(frozen=True)
class _FirewallCapability:
    """FW を systemctl で判定し、見つかったものだけ firewall.json に書く。"""

    name: str = "firewall"
    artifact: str = "firewall.json"
    format: str = "json"
    command: list[str] = field(
        default_factory=lambda: ["systemctl", "show", "<firewall-unit>"]
    )

    def collect(self, dir_path: Path) -> dict[str, Any] | None:
        report = _build_firewall_report()
        if report is None:
            return None

        output_path = dir_path / self.artifact
        output_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return {
            "name": self.name,
            "artifact": self.artifact,
            "format": self.format,
            "command": "systemctl show <firewall-unit> + firewall backend probes",
        }


FirewallCapability = _FirewallCapability()
