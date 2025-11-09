"""Pydantic models for LLM structured outputs."""

from pydantic import BaseModel, Field
from typing import List, Optional, Literal


class FontCategoryClassification(BaseModel):
    """Classification of a single font style."""
    font_size: float
    is_bold: bool
    classification: Literal["header", "content", "title"]
    header_level: Optional[int] = Field(None, ge=1, le=3, description="1=major, 2=section, 3=subsection")
    reasoning: str


class FontCategoriesResponse(BaseModel):
    """Response containing categorization of all font styles"""
    categories: List[FontCategoryClassification]


class HierarchyGroup(BaseModel):
    """A major group in the hierarchy."""
    major_header: str
    section_descriptions: List[str]


class HierarchyOrganization(BaseModel):
    """Organization of sections into major groups."""
    groups: List[HierarchyGroup]

