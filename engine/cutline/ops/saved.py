"""Saved places, shared by the app and agents."""
from typing import Annotated

from pydantic import Field

from .. import saved
from .common import ResolveError
from .registry import op


def _safely(fn, *args):
    try:
        return fn(*args)
    except saved.SavedPlaceError as e:
        raise ResolveError(str(e)) from e


@op("places", title="List saved places")
def list_saved_places() -> dict:
    """The rider's saved places, in their order. Their names also work wherever a place is asked for."""
    return {"places": saved.listing()}


@op("places", title="Save or edit a place", tags=["write"])
def save_place(
    name: Annotated[str, Field(min_length=1, max_length=40, description="What the rider calls it, e.g. Work.")],
    lat: float,
    lon: float,
    icon: Annotated[saved.Icon, Field(description="Material icon name.")] = "star",
    label: Annotated[str | None, Field(max_length=120, description="The place's own name or address.")] = None,
    sub: Annotated[str | None, Field(max_length=200)] = None,
    place_id: Annotated[str | None, Field(pattern=r"^p-[a-f0-9]{12}$", description="Give it to edit an existing place.")] = None,
) -> dict:
    """Create a saved place, or edit one when place_id is given. Names are unique, ignoring case."""
    return _safely(saved.save, place_id, name, icon, lat, lon, label, sub)


@op("places", title="Remove a saved place", tags=["write"])
def remove_saved_place(place_id: Annotated[str, Field(pattern=r"^p-[a-f0-9]{12}$")]) -> dict:
    """Delete a saved place."""
    return _safely(saved.remove, place_id)
