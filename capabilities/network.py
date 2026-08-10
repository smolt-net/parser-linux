from core.base import CommandCapability

NetworkCapability = CommandCapability(
    name="network",
    artifact="ip-addr.json",
    format="json",
    command=["ip", "-j", "a"],
)
