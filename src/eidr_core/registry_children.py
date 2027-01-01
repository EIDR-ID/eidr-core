"""A record's children, read live: the one read a forced registration rests on.

Extracted from python-tools ``eidr_tools.bmr.functions.children`` (BMRTool's
R-CREATE-11) and ``eidr_tools.records`` (2026-12-31). The second consumer is
the ``bulk_registration`` module, which reads the children when it routes a
set; BMRTool reads them again just before it sends. Both must read the answer
the same way, or a parent is empty to one and not to the other.

The answer is dangerous in one direction only. "No children" lets rows be
registered with the registry's duplicate check off, so nothing here may turn
a failure, or a body it does not understand, into an empty list.

A top-level module with nothing but the standard library, so that python-tools
can vendor it alone (0.136.0, its request of 2026-12-31): the ``registry``
package cannot be vendored. ``registry`` re-exports all three names, and a
consumer that installs the package imports them from there. The SDK is imported
when a read is made.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, NamedTuple
from xml.etree import ElementTree as ET

if TYPE_CHECKING:
    from eidr import Client as _SDKClient

__all__ = ["Child", "RegistryUnreadable", "read_children"]


class Child(NamedTuple):
    """One child of a record, as GetChildren lists it."""

    eidr_id: str
    referent_type: str = ""
    title: str = ""
    release_date: str = ""
    status: str = ""


class RegistryUnreadable(Exception):
    """The registry gave no answer that can be used. Never "there are none"."""


def _local(tag: object) -> str:
    return str(tag).rpartition("}")[2]


def _is_no_children(exc: Exception) -> bool:
    """Code 19, ``no children``: the registry reports it as an error, and it
    is the ordinary answer for a record without any."""
    return str(getattr(exc, "code", "")) == "19" or "no children" in str(exc).lower()


def read_children(client: _SDKClient, eidr_id: str) -> list[Child]:
    """The children the registry lists for a record now, of every kind.

    Every child listed counts, whatever its status. A deleted child is not
    listed (Sandbox 2, 2026-12-30); whether an alias of a live record is has
    not been measured, and counting it errs toward a parent that is not empty.

    Raises:
        RegistryUnreadable: no answer, or a success that names no child.
        EIDRAuthenticationError, EIDRClientError: wrong credentials or a wrong
            call. They would fail for every parent, so the run should stop.
    """
    from eidr import (
        EIDRAuthenticationError,
        EIDRClientError,
        EIDRError,
        GraphTraversalType,
    )

    # Any: on the 3.10 floor a checker sees the SDK's StrEnum members as str.
    get_children: Any = GraphTraversalType.GET_CHILDREN
    try:
        body = client.graph_traversal_xml(get_children, eidr_id)
    except (EIDRAuthenticationError, EIDRClientError):
        raise
    except EIDRError as exc:
        if _is_no_children(exc):
            return []
        raise RegistryUnreadable(f"children of {eidr_id}: {' '.join(str(exc).split())}") from exc
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise RegistryUnreadable(f"children of {eidr_id}: not XML ({exc})") from exc
    out = []
    for element in root.iter():
        if _local(element.tag) != "SimpleMetadata":
            continue
        cells = {_local(kid.tag): (kid.text or "").strip() for kid in element}
        if not cells.get("ID"):
            raise RegistryUnreadable(f"children of {eidr_id}: a child is listed without its ID")
        out.append(Child(cells["ID"], cells.get("ReferentType", ""), cells.get("ResourceName", ""),
                         cells.get("ReleaseDate", ""), cells.get("Status", "")))
    if not out:
        raise RegistryUnreadable(f"children of {eidr_id}: the answer lists none and does not "
                                 "say there are none")
    return out
