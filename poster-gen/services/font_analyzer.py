"""Font category analysis for PowerPoint shapes."""

from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Set, Any
from collections import defaultdict
import json


@dataclass
class FontCategory:
    """Represents a unique font style combination"""
    font_size: float
    is_bold: bool
    sample_texts: List[Dict[str, Any]]  # Sample text from shapes with this style: [{"id": shape_id, "text": text}]
    count: int

    @property
    def key(self) -> Tuple[float, bool]:
        return (self.font_size, self.is_bold)


def extract_font_categories(shapes: List[Dict]) -> List[FontCategory]:
    """Extract all unique font categories from shapes."""
    categories = defaultdict(lambda: {"shape_ids": [], "texts": []})
    for shape in shapes:
        font_size = shape.get('font_size')
        if font_size is not None:
            # Handle None values for bold - treat None as False
            bold = shape.get('bold')
            if bold is None:
                bold = False
            key = (font_size, bold)
            categories[key]["shape_ids"].append(shape['shape_id'])
            if shape.get('text'):
                categories[key]["texts"].append({
                    "id": shape['shape_id'],
                    "text": shape['text']
                })

    # Convert to FontCategory objects
    font_categories = []
    for (size, bold), data in categories.items():
        font_categories.append(FontCategory(
            font_size=size,
            is_bold=bold,
            sample_texts=data["texts"],  
            count=len(data["shape_ids"])
        ))

    # Sort by font size descending
    font_categories.sort(key=lambda x: x.font_size, reverse=True)

    return font_categories

