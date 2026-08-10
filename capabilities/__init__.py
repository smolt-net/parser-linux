"""Parser Capability レジストリ。

ビルド時に含める Capability だけをここに並べる（build.py が書き換え可能）。
"""

from core.base import ParserCapability
from core.capability import CoreCapability

from .firewall import FirewallCapability
from .network import NetworkCapability
from .routing import RoutingCapability

_REGISTRY: dict[str, ParserCapability] = {
    CoreCapability.name: CoreCapability,
    NetworkCapability.name: NetworkCapability,
    RoutingCapability.name: RoutingCapability,
    FirewallCapability.name: FirewallCapability,
}

# ビルドで絞るときの明示リスト。None ならレジストリ全件。
ENABLED: list[str] | None = None


def available_capabilities() -> list[str]:
    if ENABLED is None:
        return list(_REGISTRY.keys())
    return [name for name in ENABLED if name in _REGISTRY]


def get_capability(name: str) -> ParserCapability:
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        known = ", ".join(_REGISTRY.keys())
        raise ValueError(f"不明な Capability: {name!r}（利用可能: {known}）") from exc


def resolve_capabilities(names: list[str] | None = None) -> list[ParserCapability]:
    if names is None:
        names = available_capabilities()
    return [get_capability(name) for name in names]
