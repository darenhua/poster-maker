"""Services package for PowerPoint processing."""

from services.llm_interface import LLMInterface
from services.font_analyzer import extract_font_categories, FontCategory

__all__ = [
    'LLMInterface',
    'extract_font_categories',
    'FontCategory'
]
