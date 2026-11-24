"""Base class for every screen on the app's stack."""

from __future__ import annotations


class Screen(object):
    #: Overlays (the system menu) are drawn over the screen below them.
    overlay = False
    #: Nav section for Home (0) and Players (1); -1 for other screens.
    section = -1

    def __init__(self, app):
        self.app = app

    def on_action(self, action: str) -> bool:
        """Handle one action; True if it was used."""
        return False

    def refresh(self) -> None:
        """Rebuild from Library data (after reload, favorite change, return)."""

    def update(self, dt_ms: float) -> bool:
        """Advance animations; True while animating (a redraw is needed)."""
        return False

    def draw(self, surface) -> None:
        pass

    def on_enter(self) -> None:
        """Called when the screen becomes the top of the stack again."""
