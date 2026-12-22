"""Shared interface choices for the admin and public themes, independent of content locales."""

from typing import Literal

InterfaceLocale = Literal["en", "ru", "zh", "es", "fr", "de", "pt", "ja", "ar", "hi"]
InterfaceTheme = Literal["light", "dark"]
