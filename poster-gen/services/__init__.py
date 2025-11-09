"""Services package for PowerPoint processing."""

from services.clustering import classify_shapes, HeaderShape, ContentShape
from services.llm_interface import LLMInterface
from services.font_analyzer import extract_font_categories, FontCategory

__all__ = [
    'classify_shapes',
    'HeaderShape',
    'ContentShape',
    'LLMInterface',
    'extract_font_categories',
    'FontCategory'
]
