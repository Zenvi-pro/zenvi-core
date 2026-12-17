"""
 @file
 @brief This file contains the ThemeManager singleton, used to easily switch UI themes
 @author Jonathan Thomas <jonathan@openshot.org>

 @section LICENSE

 Copyright (c) 2008-2024 OpenShot Studios, LLC
 (http://www.openshotstudios.com). This file is part of
 OpenShot Video Editor (http://www.openshot.org), an open-source project
 dedicated to delivering high quality video editing and animation solutions
 to the world.

 OpenShot Video Editor is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.

 OpenShot Video Editor is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.

 You should have received a copy of the GNU General Public License
 along with OpenShot Library.  If not, see <http://www.gnu.org/licenses/>.
 """

import threading
from enum import Enum


class ThemeName(Enum):
    """Friendly UI theme names used in settings"""
    RETRO = "Retro"
    HUMANITY_DARK = "Humanity: Dark"
    # The Cosmic layout in every colour palette (themes/cosmic/tokens.py PALETTES has the same names)
    COSMIC = "Cosmic Dusk"
    COSMIC_BLACK = "Cosmic Black"
    COSMIC_MIDNIGHT = "Cosmic Midnight"
    COSMIC_HIGH_CONTRAST = "Cosmic High Contrast"
    COSMIC_DUSK_V2 = "Cosmic Dusk v2"
    DARK_MODERN = "Dark Modern"
    DARK_PLUS = "Dark+"
    DARK_HIGH_CONTRAST = "Dark High Contrast"
    ABYSS = "Abyss"
    KIMBIE_DARK = "Kimbie Dark"
    MONOKAI = "Monokai"
    MONOKAI_DIMMED = "Monokai Dimmed"
    RED = "Red"
    SOLARIZED_DARK = "Solarized Dark"
    TOMORROW_NIGHT_BLUE = "Tomorrow Night Blue"

    @staticmethod
    def cosmic_names():
        """Every colour variant of the Cosmic theme (they share one theme class and layout)."""
        return tuple(theme.value for theme in ThemeName
                     if theme not in (ThemeName.RETRO, ThemeName.HUMANITY_DARK))

    @staticmethod
    def get_sorted_theme_names():
        """Return a sorted list of theme names"""
        return sorted([theme.value for theme in ThemeName])

    @staticmethod
    def find_by_name(name):
        """Return a theme ENUM which matches a name.

        A name an earlier build saved is mapped to its replacement. An unknown name falls back to the default
        theme (Cosmic Dusk), not to an older one: a stale setting must not change how the app looks.
        """
        from themes.cosmic.tokens import LEGACY_PALETTE_NAMES
        name = LEGACY_PALETTE_NAMES.get(name, name)
        for theme in ThemeName:
            if theme.value == name:
                return theme
        return ThemeName.COSMIC


class ThemeManager:
    """Singleton Theme Manager class, used to easily switch between UI themes"""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, app=None):
        """Override new method, so the same instance is always returned (i.e. singleton)"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(ThemeManager, cls).__new__(cls)
                    cls._instance.app = app
                    cls._instance.original_style = app.style().objectName() if app else None
                    cls._instance.original_palette = app.palette() if app else None
                    cls._instance.current_theme = None
        return cls._instance

    def apply_theme(self, name):
        """Apply a new UI theme. Expects a ThemeName ENUM as the arg."""
        theme_enum = ThemeName.find_by_name(name)

        if theme_enum == ThemeName.HUMANITY_DARK:
            from themes.humanity.theme import HumanityDarkTheme
            self.current_theme = HumanityDarkTheme(self.app)
        elif theme_enum == ThemeName.RETRO:
            from themes.humanity.theme import Retro
            self.current_theme = Retro(self.app)
        elif theme_enum.value in ThemeName.cosmic_names():
            from themes.cosmic.theme import CosmicTheme
            self.current_theme = CosmicTheme(self.app, palette=theme_enum.value)

        # Set name on theme instance
        self.current_theme.name = theme_enum.value

        # Apply theme
        self.current_theme.apply_theme()
        return self.current_theme

    def get_current_theme(self):
        """Return the current theme instance, or None if no theme is applied."""
        return self.current_theme
