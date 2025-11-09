# Hierarchical Clustering V2 - Font-Based Simple Line-by-Line Implementation Plan

## Overview

Building on the successful Phase 1.5 font categorization, this plan implements a simple line-by-line algorithm to construct a proper hierarchical tree from PowerPoint shapes. The algorithm uses the markdown file as ground truth with a simple rule: **any header or content following a header belongs to that header until we hit a same-or-higher-level header**.

## Current State Analysis

### What's Been Implemented (Phase 1.5):
- Font category extraction from shapes (font size + bold → category)
- LLM-based font categorization into header levels (1-3) and content
- Successful mapping: `{(28.0, True): ('header', 1), (18.5, True): ('header', 2), (14.0, True): ('header', 3), ...}`
- Test script confirms font categorization works correctly

### Key Discoveries:
- Level 1 headers (28pt, Bold): Major sections like "Introduction", "Methods", "Results"
- Level 2 headers (18.5pt, Bold): Sub-sections like "Research Question 1", "Conclusions"
- Level 3 headers (14pt, Bold): Sub-sub-sections like "Participants", "Instrument"
- Content (various sizes, not bold): Regular text, bullet points, descriptions
- The markdown file shows correct hierarchical grouping that we need to replicate

### Current Issues:
- `hierarchy_to_schema` function still has placeholder BFS logic
- No actual tree building based on font categories
- No connection between markdown structure and shape organization

## Desired End State

A working system that:
1. Reads markdown line-by-line to understand hierarchy
2. Uses simple ownership rule: content belongs to most recent header until next same-or-higher-level header
3. Fuzzy matches PowerPoint shapes to markdown lines
4. Builds tree by placing shapes in same hierarchy position as their matched markdown lines
5. Validates all shapes appear exactly once in the tree

### Success Criteria:

#### Automated Verification:
- [ ] Main script runs without errors: `python main.py`
- [ ] All shapes are included in output tree (100% coverage)
- [ ] Tree depth does not exceed 3 levels
- [ ] JSON serialization works: output is valid JSON

#### Manual Verification:
- [ ] "Introduction" group contains "Research Questions" and "Background" as children
- [ ] "Methods" group contains "Participants", "Instrument", "Administration" as children
- [ ] "Results" group contains "Research Question 1/2/3" as children
- [ ] "Discussion" group contains "Conclusions" and "Recommendations" as children
- [ ] Content shapes are correctly associated with their nearest header

## What We're NOT Doing

- Not implementing research task generation/answering (lines 160-172)
- Not implementing fillable modification logic (lines 174-177)
- Not handling multiple slides (only first slide)
- Not using spatial clustering algorithms
- Not matching shapes to JSON blocks
- Not implementing complex recursive parsers

## Implementation Approach

Simple line-by-line reading of markdown with ownership tracking, combined with fuzzy text matching to map shapes to hierarchy positions.

## Phase 2: Simple Markdown Line Reader

### Overview
Read markdown line-by-line and track which header owns each line using the simple rule.

### Changes Required:

#### 1. Create Simple Markdown Reader Module
**File**: `services/markdown_hierarchy.py`

```python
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
```

### Success Criteria:

#### Automated Verification:
- [ ] Module imports: `python -c "from services.markdown_hierarchy import read_markdown_hierarchy"`
- [ ] Text normalization works: `python -c "from services.markdown_hierarchy import normalize_text; print(normalize_text('• Test'))"`

---

## Phase 3: Build Tree from Markdown Ownership

### Overview
Build the Schema tree by grouping shapes according to their markdown ownership.

### Changes Required:

#### 1. Create Tree Builder
**File**: `services/tree_builder.py`

```python
"""Build hierarchical tree from markdown ownership."""

from dataclasses import dataclass
from typing import List, Dict, Optional
from collections import defaultdict
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import Shape, Schema, Fillable


@dataclass
class ShapeWithOwnership:
    """Shape with its hierarchical ownership info."""
    shape: Shape
    owner_l1: Optional[str]
    owner_l2: Optional[str]
    owner_l3: Optional[str]
    is_header: bool
    header_level: Optional[int]


def build_tree_from_ownership(shapes_with_ownership: List[ShapeWithOwnership]) -> Schema:
    """
    Build Schema tree by grouping shapes according to ownership.

    Algorithm:
    1. Group all shapes by their L1 owner
    2. Within each L1 group, group by L2 owner
    3. Within each L2 group, group by L3 owner
    4. Remaining items are content (Fillables)
    """

    # Separate headers from content
    l1_headers = [s for s in shapes_with_ownership if s.is_header and s.header_level == 1]
    l2_headers = [s for s in shapes_with_ownership if s.is_header and s.header_level == 2]
    l3_headers = [s for s in shapes_with_ownership if s.is_header and s.header_level == 3]
    content = [s for s in shapes_with_ownership if not s.is_header]

    # Group content by ownership
    content_by_l3 = defaultdict(list)  # {(l1, l2, l3): [content]}
    content_by_l2 = defaultdict(list)  # {(l1, l2): [content]} - no L3 owner
    content_by_l1 = defaultdict(list)  # {l1: [content]} - no L2/L3 owner

    for c in content:
        if c.owner_l3:
            content_by_l3[(c.owner_l1, c.owner_l2, c.owner_l3)].append(c)
        elif c.owner_l2:
            content_by_l2[(c.owner_l1, c.owner_l2)].append(c)
        elif c.owner_l1:
            content_by_l1[c.owner_l1].append(c)

    # Build tree from top down
    major_groups = []

    for l1_header in l1_headers:
        l1_name = l1_header.shape.text or l1_header.shape.name

        # Find all L2 headers under this L1
        l2_children = [h for h in l2_headers if normalize_match(h.owner_l1, l1_name)]

        l2_groups = []
        for l2_header in l2_children:
            l2_name = l2_header.shape.text or l2_header.shape.name

            # Find all L3 headers under this L2
            l3_children = [h for h in l3_headers
                          if normalize_match(h.owner_l1, l1_name)
                          and normalize_match(h.owner_l2, l2_name)]

            l3_groups = []
            for l3_header in l3_children:
                l3_name = l3_header.shape.text or l3_header.shape.name

                # Find content under this L3
                l3_content_key = (l1_name, l2_name, l3_name)
                l3_content = []

                # Try all possible normalized versions
                for key, contents in content_by_l3.items():
                    if (normalize_match(key[0], l1_name) and
                        normalize_match(key[1], l2_name) and
                        normalize_match(key[2], l3_name)):
                        l3_content.extend(contents)

                if l3_content:
                    l3_fillables = [
                        Fillable(
                            reason_fillable=f"Content under {l3_name}",
                            shape=c.shape
                        )
                        for c in l3_content
                    ]
                    l3_groups.append(Schema(
                        group_description=l3_name,
                        groups=l3_fillables
                    ))

            # Find content directly under L2 (no L3 owner)
            l2_content = []
            for key, contents in content_by_l2.items():
                if normalize_match(key[0], l1_name) and normalize_match(key[1], l2_name):
                    l2_content.extend(contents)

            l2_fillables = [
                Fillable(
                    reason_fillable=f"Content under {l2_name}",
                    shape=c.shape
                )
                for c in l2_content
            ]

            # Combine L3 groups and L2 direct content
            l2_children_groups = l3_groups + l2_fillables

            if l2_children_groups:
                l2_groups.append(Schema(
                    group_description=l2_name,
                    groups=l2_children_groups
                ))

        # Find content directly under L1 (no L2 owner)
        l1_content = content_by_l1.get(l1_name, [])
        l1_fillables = [
            Fillable(
                reason_fillable=f"Content under {l1_name}",
                shape=c.shape
            )
            for c in l1_content
        ]

        # Combine L2 groups and L1 direct content
        l1_children_groups = l2_groups + l1_fillables

        if l1_children_groups:
            major_groups.append(Schema(
                group_description=l1_name,
                groups=l1_children_groups
            ))

    # Create root
    return Schema(
        group_description="PowerPoint Slide Hierarchy",
        groups=major_groups
    )


def normalize_match(text1: Optional[str], text2: Optional[str]) -> bool:
    """Check if two texts match after normalization."""
    if text1 is None or text2 is None:
        return text1 == text2

    import re
    norm1 = ' '.join(text1.split()).lower()
    norm1 = re.sub(r'[^a-z0-9\s]', '', norm1)
    norm2 = ' '.join(text2.split()).lower()
    norm2 = re.sub(r'[^a-z0-9\s]', '', norm2)

    return norm1 == norm2
```

### Success Criteria:

#### Automated Verification:
- [ ] Module imports: `python -c "from services.tree_builder import build_tree_from_ownership"`
- [ ] Normalize match works: `python -c "from services.tree_builder import normalize_match; print(normalize_match('Test', 'test'))"`

---

## Phase 4: Update Main Orchestration

### Overview
Update the main `hierarchy_to_schema` function to use the simple line-by-line approach.

### Changes Required:

#### 1. Update hierarchy_to_schema Function
**File**: `main.py`
**Changes**: Replace lines 140-157

```python
def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    """Build hierarchical tree from PowerPoint shapes using simple line-by-line markdown reading."""
    import json
    import os
    from services.font_analyzer import extract_font_categories
    from services.llm_interface import LLMInterface
    from services.markdown_hierarchy import (
        read_markdown_hierarchy,
        assign_ownership_from_shapes,
        match_shape_to_hierarchy,
        normalize_text
    )
    from services.tree_builder import build_tree_from_ownership, ShapeWithOwnership
    from services.validation import validate_schema_tree

    # Step 1: Load markdown
    with open("slide_as_md.md", "r") as f:
        slides_as_md = f.read()

    print("[1] Loaded markdown file")

    # Step 2: Extract font categories from shapes
    text_shapes = [s for s in shapes if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']]
    shapes_data = [
        {
            'shape_id': s.shape_id,
            'name': s.name,
            'font_size': s.font_size,
            'bold': s.bold,
            'text': s.text or s.name,
        }
        for s in text_shapes
    ]

    font_categories = extract_font_categories(shapes_data)
    print(f"[2] Found {len(font_categories)} unique font categories")

    # Step 3: Get font categorization (from Phase 1.5)
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            llm = LLMInterface(api_key=api_key, md_content=slides_as_md)
            font_mapping = llm.categorize_font_styles(font_categories)
            print("[3] Font categorization completed via LLM")
        except Exception as e:
            print(f"[3] LLM failed ({e}), using fallback")
            font_mapping = fallback_font_mapping(font_categories)
    else:
        print("[3] No API key, using fallback font mapping")
        font_mapping = fallback_font_mapping(font_categories)

    # Step 4: Classify shapes using font mapping
    shapes_with_levels = []
    for shape in text_shapes:
        key = (shape.font_size, shape.bold if shape.bold is not None else False)
        classification, level = font_mapping.get(key, ('content', None))

        if classification == 'title':
            continue  # Skip titles

        shapes_with_levels.append({
            'text': shape.text or shape.name,
            'level': level,
            'shape_id': shape.shape_id,
            'shape': shape,
            'is_header': classification == 'header'
        })

    print(f"[4] Classified {len(shapes_with_levels)} shapes")

    # Step 5: Read markdown and assign ownership
    md_lines = read_markdown_hierarchy(slides_as_md, font_mapping)
    md_lines = assign_ownership_from_shapes(md_lines, shapes_with_levels)
    print(f"[5] Processed {len(md_lines)} markdown lines with ownership")

    # Step 6: Match each shape to its markdown line and get ownership
    shapes_with_ownership = []

    for shape_info in shapes_with_levels:
        # Find matching markdown line
        md_match = match_shape_to_hierarchy(shape_info['text'], md_lines)

        if md_match:
            shapes_with_ownership.append(ShapeWithOwnership(
                shape=shape_info['shape'],
                owner_l1=md_match.owner_l1,
                owner_l2=md_match.owner_l2,
                owner_l3=md_match.owner_l3,
                is_header=shape_info['is_header'],
                header_level=shape_info['level']
            ))
        else:
            # Couldn't match - treat as orphan content
            print(f"    Warning: Couldn't match shape: {shape_info['text'][:50]}")
            shapes_with_ownership.append(ShapeWithOwnership(
                shape=shape_info['shape'],
                owner_l1=None,
                owner_l2=None,
                owner_l3=None,
                is_header=shape_info['is_header'],
                header_level=shape_info['level']
            ))

    print(f"[6] Matched {len(shapes_with_ownership)} shapes to hierarchy positions")

    # Step 7: Build tree from ownership
    root_schema = build_tree_from_ownership(shapes_with_ownership)
    print("[7] Built hierarchical tree")

    # Step 8: Validate
    validation = validate_schema_tree(root_schema, shapes)
    if not validation.is_valid:
        print(f"[8] Warning: Validation issues found:")
        for error in validation.errors:
            print(f"    ERROR: {error}")
    else:
        print(f"[8] Validation passed: {validation.stats}")

    # Step 9: Output JSON
    schema_dict = schema_to_dict_for_llm(root_schema)
    print("\n=== Hierarchical Schema (JSON) ===")
    print(json.dumps(schema_dict, indent=2))

    return root_schema


def fallback_font_mapping(font_categories):
    """Fallback heuristic for font categorization."""
    mapping = {}
    for cat in font_categories:
        key = (cat.font_size, cat.is_bold)
        if cat.font_size >= 24 and cat.is_bold:
            mapping[key] = ('header', 1)
        elif cat.font_size >= 18 and cat.is_bold:
            mapping[key] = ('header', 2)
        elif cat.font_size >= 14 and cat.is_bold:
            mapping[key] = ('header', 3)
        else:
            mapping[key] = ('content', None)
    return mapping
```

### Success Criteria:

#### Automated Verification:
- [ ] Script runs: `python main.py`
- [ ] No import errors occur
- [ ] JSON output is generated

#### Manual Verification:
- [ ] Tree structure matches markdown hierarchy
- [ ] All major sections appear at level 1
- [ ] Sub-sections properly nested under parents

---

## Phase 5: Validation (Already Exists)

### Overview
The validation module from `services/validation.py` already exists and works correctly. No changes needed.

### Success Criteria:

#### Automated Verification:
- [ ] Validation runs without errors
- [ ] Coverage is reported correctly

---

## Testing Strategy

### Create Integration Test
**File**: `test_simple_hierarchy.py`

```python
"""Test the simple line-by-line hierarchy building."""

import os
from main import import_powerpoint, hierarchy_to_schema


def test_simple_hierarchy():
    """Test the complete workflow."""
    print("=" * 60)
    print("Testing Simple Line-by-Line Hierarchy Building")
    print("=" * 60)

    # Import PowerPoint
    print("\n[1] Importing PowerPoint...")
    shapes = import_powerpoint("poster.pptx")
    print(f"    Loaded {len(shapes)} shapes")

    # Build hierarchy
    print("\n[2] Building hierarchy...")
    schema = hierarchy_to_schema(shapes)

    # Check structure
    print("\n[3] Checking structure...")
    assert schema is not None
    assert len(schema.groups) > 0
    print(f"    Root has {len(schema.groups)} major groups")

    # Check specific groups exist
    group_names = [g.group_description for g in schema.groups]
    print(f"    Major groups: {group_names}")

    expected_groups = ["Introduction", "Methods", "Results", "Discussion"]
    for expected in expected_groups:
        found = any(expected.lower() in name.lower() for name in group_names if name)
        if found:
            print(f"    ✓ Found {expected}")
        else:
            print(f"    ✗ Missing {expected}")

    print("\n✅ Test completed!")


if __name__ == "__main__":
    test_simple_hierarchy()
```

### Manual Testing Steps:
1. Run `python test_phase1_5.py` to verify font categorization still works
2. Run `python test_simple_hierarchy.py` to test complete pipeline
3. Verify JSON output shows proper nesting:
   - Introduction → Research Questions, Background
   - Methods → Participants, Instrument, Administration
   - Results → Research Question 1/2/3
   - Discussion → Conclusions, Recommendations
4. Check all text shapes appear exactly once in output

## Performance Considerations

- Single pass through markdown (O(n) where n = number of lines)
- Single pass through shapes for matching (O(m) where m = number of shapes)
- Tree building is O(m) with simple dictionary lookups
- No complex recursion or backtracking
- Very fast and simple algorithm

## Migration Notes

- Previous Phase 1.5 implementation remains intact
- Much simpler than the original plan - no complex parsers needed
- Font mapping can be cached to avoid repeated LLM calls
- Markdown ownership provides clear grouping logic
