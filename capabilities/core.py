from .base import CommandCapability

CoreCapability = CommandCapability(
    name="core",
    artifact="hostnamectl.json",
    format="json",
    command=["hostnamectl", "--json=short"],
)
