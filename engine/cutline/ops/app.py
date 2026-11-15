"""Shipping the standalone app: over-the-air updates and the APK (ADR 0011)."""
from typing import Annotated

from pydantic import Field

from .. import appupdates
from .common import ResolveError
from .registry import op


@op("system", title="Standalone app updates")
def app_updates() -> dict:
    """Over-the-air updates published per runtime version (newest first), and the APK
    phones install from ``/v1/app-updates/cutline.apk``. A phone gets the newest update
    for its own runtime version on its next launch."""
    return appupdates.status()


@op("system", title="Publish an app update", tags=["write"])
def publish_app_update(
    message: Annotated[str, Field(max_length=200, description="What changed, for the update list.")] = "",
) -> dict:
    """Export the app's current JavaScript and assets and publish them to phones running
    an APK with the same native code. Takes about a minute. Native changes (a new native
    library, an app.json plugin, an Expo upgrade) change the runtime version: build a new
    APK with ``app/scripts/build-apk.sh`` instead."""
    try:
        return appupdates.publish(message)
    except appupdates.UpdateError as e:
        raise ResolveError(str(e)) from e
