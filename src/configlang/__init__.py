"""Parser and XML translator for the educational configuration language."""

from .translator import TranslationError, translate

__all__ = ["TranslationError", "translate"]
