"""LLM interface for semantic classification and grouping decisions."""

import os
import json
from typing import Dict, Optional, List, Tuple
from openai import OpenAI
from services.llm_models import (
    FontCategoriesResponse,
    FontCategoryClassification,
    ClusterValidation,
    HierarchyOrganization
)
from services.font_analyzer import FontCategory


class LLMInterface:
    """Interface for OpenAI API calls with structured outputs."""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-2024-08-06",
                 json_context: Optional[List[Dict]] = None, md_content: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key not provided")
        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.json_context = json_context or []  # Full JSON blocks from slide
        self.md_content = md_content or ""  # Full markdown content

    def categorize_font_styles(self, font_categories: List[FontCategory]) -> Dict[Tuple[float, bool], Tuple[str, Optional[int]]]:
        """
        One-time categorization of all font styles into header levels or content.
        Returns mapping of (font_size, is_bold) -> (classification, header_level)
        """

        # Prepare categories for LLM
        categories_data = []
        for cat in font_categories:
            categories_data.append({
                "font_size": cat.font_size,
                "is_bold": cat.is_bold,
                "count": cat.count,
                "sample_texts": ', '.join([text['text'] for text in cat.sample_texts])
            })

        system_prompt = """You are analyzing PowerPoint font patterns to identify hierarchy levels.

Important rules:
- TITLE: The slide title (usually largest, at top) - NOT a header since it doesn't describe content below it
- HEADER Level 1: Major section headers that group multiple subsections
- HEADER Level 2: Section headers that group related content
- HEADER Level 3: Subsection headers for smaller groupings
- CONTENT: Regular text content, descriptions, details

Use the content of each text of each category to determine levels. 
"""

        user_prompt = f"""Categorize these font styles found in the PowerPoint:

FONT STYLES (sorted by size):
{json.dumps(categories_data, indent=2)}

For each font style, determine if it's a TITLE, HEADER (with level 1-3), or CONTENT.
Consider the font size, boldness, frequency of use, and sample texts of textboxes that are in this category.
"""

        response = self.client.beta.chat.completions.parse(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format=FontCategoriesResponse
        )

        result = response.choices[0].message.parsed

        # Build mapping dictionary
        font_mapping = {}
        for cat_class in result.categories:
            key = (cat_class.font_size, cat_class.is_bold)
            if cat_class.classification == "title":
                font_mapping[key] = ("title", None)
            elif cat_class.classification == "header":
                font_mapping[key] = ("header", cat_class.header_level)
            else:
                font_mapping[key] = ("content", None)

        # Print categorization for debugging
        print("\n=== Font Style Categorization ===")
        for cat_class in result.categories:
            level_str = f"Level {cat_class.header_level}" if cat_class.header_level else ""
            print(f"Size {cat_class.font_size}, Bold={cat_class.is_bold} -> "
                    f"{cat_class.classification} {level_str}")
            print(f"  Reasoning: {cat_class.reasoning}")
        print("================================\n")

        return font_mapping


