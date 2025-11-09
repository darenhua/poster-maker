"""Simple line-by-line markdown hierarchy reader."""

from dataclasses import dataclass
from typing import List, Optional, Dict
from difflib import SequenceMatcher


@dataclass
class MarkdownLine:
    """A single line from the markdown with its ownership info."""
    line_num: int
    text: str
    owner_l1: Optional[str] = None  # Which L1 header owns this line
    owner_l2: Optional[str] = None  # Which L2 header owns this line
    owner_l3: Optional[str] = None  # Which L3 header owns this line
    is_header: bool = False
    header_level: Optional[int] = None


def normalize_text(text: str) -> str:
    """Normalize text for comparison."""
    import re
    # Remove extra whitespace
    text = ' '.join(text.split())
    # Remove bullet points
    text = re.sub(r'^[•\-\*]\s+', '', text)
    # Remove numbering
    text = re.sub(r'^\d+\.\s+', '', text)
    # Remove punctuation
    text = re.sub(r'[.,;:!?]+$', '', text)
    return text.strip()


def calculate_similarity(text1: str, text2: str) -> float:
    """Calculate similarity between two texts."""
    norm1 = normalize_text(text1).lower()
    norm2 = normalize_text(text2).lower()

    if norm1 == norm2:
        return 1.0
    if norm1 in norm2 or norm2 in norm1:
        return 0.9

    return SequenceMatcher(None, norm1, norm2).ratio()


def read_markdown_hierarchy(md_content: str, font_mapping: Dict) -> List[MarkdownLine]:
    """
    Read markdown line-by-line and assign ownership.

    Simple rule: Any line after a header belongs to that header
    until we hit a same-or-higher-level header.
    """
    lines = md_content.split('\n')
    result = []

    # Track current owner at each level
    current_l1 = None
    current_l2 = None
    current_l3 = None

    for i, line in enumerate(lines):
        if not line.strip():
            continue

        # Determine if this is a header by trying to fuzzy match to known headers
        # We'll use font_mapping to know what header levels exist
        is_header = False
        header_level = None

        # Check if line looks like a header (simple heuristic based on length and punctuation)
        normalized = normalize_text(line)

        # Headers are typically short and don't end with periods
        if len(normalized) < 100 and not normalized.endswith('.'):
            # Try to guess level by checking against known header patterns
            # Level 1: typically all caps or title case, short
            # Level 2: title case, medium length
            # Level 3: may have colons

            if len(normalized) < 30 and normalized[0].isupper():
                # Likely a header - we'll categorize it as we build
                is_header = True
                # Will be categorized by font matching later

        md_line = MarkdownLine(
            line_num=i,
            text=line,
            is_header=is_header,
            owner_l1=current_l1,
            owner_l2=current_l2,
            owner_l3=current_l3
        )

        result.append(md_line)

    return result


def assign_ownership_from_shapes(
    md_lines: List[MarkdownLine],
    shapes_with_levels: List[Dict]  # [{text, level, shape_id}, ...]
) -> List[MarkdownLine]:
    """
    Assign proper ownership by matching shapes to lines.

    Args:
        md_lines: Lines from markdown
        shapes_with_levels: Shapes with their font-classified levels
            [{'text': 'Introduction', 'level': 1, 'shape_id': 5}, ...]
    """
    # First, match each shape to its best markdown line
    shape_to_line = {}

    for shape in shapes_with_levels:
        best_match_idx = None
        best_similarity = 0

        for idx, md_line in enumerate(md_lines):
            similarity = calculate_similarity(shape['text'], md_line.text)
            if similarity > best_similarity and similarity > 0.7:
                best_similarity = similarity
                best_match_idx = idx

        if best_match_idx is not None:
            shape_to_line[shape['shape_id']] = best_match_idx
            # Mark this line as a header with its level
            md_lines[best_match_idx].is_header = True
            md_lines[best_match_idx].header_level = shape['level']

    # Second pass: assign ownership using the simple rule
    current_l1 = None
    current_l2 = None
    current_l3 = None

    for md_line in md_lines:
        if md_line.is_header and md_line.header_level:
            level = md_line.header_level
            header_text = normalize_text(md_line.text)

            if level == 1:
                # New L1 - reset everything below
                current_l1 = header_text
                current_l2 = None
                current_l3 = None
                md_line.owner_l1 = None  # L1 headers don't have L1 owners
            elif level == 2:
                # New L2 - reset L3
                current_l2 = header_text
                current_l3 = None
                md_line.owner_l1 = current_l1
                md_line.owner_l2 = None  # L2 headers don't have L2 owners
            elif level == 3:
                # New L3
                current_l3 = header_text
                md_line.owner_l1 = current_l1
                md_line.owner_l2 = current_l2
                md_line.owner_l3 = None  # L3 headers don't have L3 owners
        else:
            # Content line - belongs to current headers
            md_line.owner_l1 = current_l1
            md_line.owner_l2 = current_l2
            md_line.owner_l3 = current_l3

    return md_lines


def match_shape_to_hierarchy(
    shape_text: str,
    md_lines: List[MarkdownLine],
    threshold: float = 0.7
) -> Optional[MarkdownLine]:
    """Match a shape to its corresponding markdown line."""
    best_match = None
    best_similarity = 0

    for md_line in md_lines:
        similarity = calculate_similarity(shape_text, md_line.text)
        if similarity > best_similarity and similarity >= threshold:
            best_similarity = similarity
            best_match = md_line

    return best_match
