from core.base import CommandCapability

RoutingCapability = CommandCapability(
    name="routing",
    artifact="ip-route.json",
    format="json",
    command=["ip", "-j", "route"],
)
