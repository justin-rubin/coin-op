"""All games: the whole library as stacked rows, one per category (Action,
Fighting, Platformers, ...) and then one per system. Same hero-and-rows layout
as Home; up/down moves between rows, left/right along one."""

from __future__ import annotations

from coinop.ui.home import HomeScreen


class AllGamesScreen(HomeScreen):
    section = 2

    def row_defs(self, lib) -> list:
        return list(lib.by_category()) + list(lib.by_system())

    def initial_focus_id(self, lib) -> str:
        return ""  # start at the top-left, not on Home's featured game

    def eyebrow(self, g) -> str:
        if self.rows:
            return self.rows[self.row].title
        return "All games"
