"""Core Capability: ホスト名・OS / ディストリビューション・カーネル・chassis など。"""

from .base import CommandCapability

CoreCapability = CommandCapability(
    name="core",
    artifact="hostnamectl.json",
    format="json",
    command=["hostnamectl", "--json=short"],
)
