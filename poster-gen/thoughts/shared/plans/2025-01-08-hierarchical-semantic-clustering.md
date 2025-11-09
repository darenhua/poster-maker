# Hierarchical Semantic Clustering Implementation Plan

## Overview

Transform flat PowerPoint shape lists into a hierarchical tree structure (Schema/Fillable AST) using font-based categorization and BFS tree construction. The system uses font size and boldness as the primary heuristic for detecting grouping categories, then builds a hierarchy by parsing markdown content and mapping it to the font categories.

## Current State Analysis

**Phase 1.5 Completed**:
- Shape dataclass includes font attributes (font_size, bold, font_color, text)
- Font analyzer module (`services/font_analyzer.py`) extracts unique font categories
- LLM interface categorizes font styles into headers (levels 1-3), titles, and content
- Test script confirms font categorization is working

**Font Mapping Results**:
```
{(28.0, True): ('header', 1),   # Major section headers
 (18.5, True): ('header', 2),    # Section headers
 (14.0, True): ('header', 3),    # Subsection headers
 (14.0, False): ('content', None), # Regular content
 (11.0, False): ('content', None), # Smaller content
 (11.0, True): ('header', 3),    # Small bold headers
 (9.5, False): ('content', None),
 (7.5, False): ('content', None),
 (6.0, False): ('content', None)}
```

**Still Needed**:
- BFS algorithm to build hierarchical tree from categorized shapes
- Fuzzy matching between markdown content and shape text
- Tree construction that respects the markdown structure

## Desired End State

A working system that:
1. Uses font-based categorization to identify headers (L1/L2/L3) and content
2. Parses the markdown file to understand the correct hierarchical structure
3. Builds a tree using BFS where:
   - Level 1 headers are top-level groups (Introduction, Methods, Results, Discussion, References)
   - Level 2 headers are sections within those groups
   - Level 3 headers and content are leaves within sections
4. Maps PowerPoint shapes to markdown structure using fuzzy text matching

### Success Criteria:

#### Automated Verification:
- [ ] All Python modules import without errors: `python -c "from services import clustering, llm_interface, validation"`
- [ ] Type checking passes: `python -m mypy main.py services/*.py`
- [ ] Unit tests pass: `python -m pytest tests/`
- [ ] Main script runs without errors: `python main.py`

#### Manual Verification:
- [ ] Generated Schema tree correctly groups related shapes
- [ ] Headers are properly identified and used as group descriptions
- [ ] Tree depth does not exceed 3 levels
- [ ] All text shapes appear exactly once in the tree

## What We're NOT Doing

- Not using spatial proximity for clustering (using font-based categorization instead)
- Not implementing the research task generation/answering (that's for later phases)
- Not implementing the fillable modification logic (that's for later phases)
- Not handling multiple slides (only processing first slide)
- Not implementing GUI or interactive features
- Not using the original bottom-up clustering approach

## Implementation Approach

1. **Font-based categorization** (Phase 1.5 - COMPLETED): Use font size and boldness to categorize shapes
2. **Markdown parsing**: Parse the markdown file to extract the hierarchical structure
3. **Fuzzy matching**: Map shapes to markdown sections using text similarity
4. **BFS tree construction**: Build the tree starting from Level 1 headers and working down

## Phase 1: Fix Data Models and Setup Module Structure

### Overview
Fix existing dataclass issues and create the modular architecture.

### Changes Required:

#### 1. Update Shape Dataclass to Include Font Attributes
**File**: `main.py`
**Changes**: Update lines 12-21

```python
@dataclass
class Shape:
    name: str
    shape_id: int
    shape_type: str
    top: int
    left: int
    width: int
    height: int
    rotation: float = 0.0
    vertical_anchor: Optional[str] = None
    word_wrap: bool = True
    font_size: Optional[float] = None
    bold: Optional[bool] = None
    font_color: Optional[str] = None
    font_fill: Optional[str] = None
```

#### 2. Fix Fillable Dataclass
**File**: `main.py`
**Changes**: Update lines 24-26

```python
@dataclass
class Fillable:
    reason_fillable: str
    shape: Shape
```

#### 3. Create Module Structure
**Files to Create**:
- `services/__init__.py`
- `services/clustering.py`
- `services/llm_interface.py`
- `services/validation.py`

#### 4. Fix schema_to_dict_for_llm
**File**: `main.py`
**Changes**: Update lines 31-44

```python
def schema_to_dict_for_llm(schema: Schema | Fillable) -> dict:
    """Recursively serialize Schema dataclass to a dictionary suitable for JSON."""
    if isinstance(schema, Fillable):
        return {
            "type": "fillable",
            "reason_fillable": schema.reason_fillable,
            "shape": {
                "name": schema.shape.name,
                "shape_id": schema.shape.shape_id,
                "shape_type": schema.shape.shape_type,
                "top": schema.shape.top,
                "left": schema.shape.left,
                "width": schema.shape.width,
                "height": schema.shape.height,
            },
        }
    else:
        return {
            "type": "schema",
            "group_description": schema.group_description,
            "groups": [schema_to_dict_for_llm(group) for group in schema.groups],
        }
```

### Success Criteria:

#### Automated Verification:
- [ ] Module imports work: `python -c "import services"`
- [ ] Dataclass serialization works: `python -c "from main import Fillable, Shape, schema_to_dict_for_llm; import json; s = Shape('test', 1, 'TEXT_BOX', 0, 0, 100, 50); f = Fillable('test reason', s); print(json.dumps(schema_to_dict_for_llm(f)))"`

---

## Phase 1.5: Font-Based Category Analysis

### Overview
Analyze all unique font size/bold combinations to determine category levels before any shape classification. Pass all font categories to LLM for one-time categorization.

### Changes Required:

#### 1. Create Font Category Analysis
**File**: `services/font_analyzer.py`

```python
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Set
from collections import defaultdict
import json

@dataclass
class FontCategory:
    """Represents a unique font style combination"""
    font_size: float
    is_bold: bool
    shape_ids: List[int]  # All shapes with this font style
    sample_texts: List[str]  # Sample text from shapes with this style
    count: int

    @property
    def key(self) -> Tuple[float, bool]:
        return (self.font_size, self.is_bold)

def extract_font_categories(shapes: List[Dict]) -> List[FontCategory]:
    """Extract all unique font categories from shapes."""
    categories = defaultdict(lambda: {"shape_ids": [], "texts": []})

    for shape in shapes:
        if shape.get('font_size') is not None:
            key = (shape['font_size'], shape.get('bold', False))
            categories[key]["shape_ids"].append(shape['shape_id'])
            if shape.get('name'):
                categories[key]["texts"].append(shape['name'][:50])  # First 50 chars

    # Convert to FontCategory objects
    font_categories = []
    for (size, bold), data in categories.items():
        font_categories.append(FontCategory(
            font_size=size,
            is_bold=bold,
            shape_ids=data["shape_ids"],
            sample_texts=data["texts"][:5],  # Keep first 5 samples
            count=len(data["shape_ids"])
        ))

    # Sort by font size descending
    font_categories.sort(key=lambda x: x.font_size, reverse=True)

    return font_categories
```

#### 2. Create Font Categorization Models
**File**: `services/llm_models.py` (add to existing)

```python
class FontCategoryClassification(BaseModel):
    font_size: float
    is_bold: bool
    classification: Literal["header", "content", "title"]
    header_level: Optional[int] = Field(None, ge=1, le=3, description="1=major, 2=section, 3=subsection")
    reasoning: str

class FontCategoriesResponse(BaseModel):
    """Response containing categorization of all font styles"""
    categories: List[FontCategoryClassification]
```

#### 3. Add Font Category Classification to LLM Interface
**File**: `services/llm_interface.py` (add method)

```python
def categorize_font_styles(self, font_categories: List[FontCategory]) -> Dict[Tuple[float, bool], str]:
    """
    One-time categorization of all font styles into header levels or content.
    Returns mapping of (font_size, is_bold) -> classification
    """

    # Prepare categories for LLM
    categories_data = []
    for cat in font_categories:
        categories_data.append({
            "font_size": cat.font_size,
            "is_bold": cat.is_bold,
            "count": cat.count,
            "sample_texts": cat.sample_texts[:3]  # Show first 3 examples
        })

    system_prompt = """You are analyzing PowerPoint font patterns to identify hierarchy levels.

    Important rules:
    - TITLE: The slide title (usually largest, at top) - NOT a header since it doesn't describe content below it
    - HEADER Level 1: Major section headers that group multiple subsections
    - HEADER Level 2: Section headers that group related content
    - HEADER Level 3: Subsection headers for smaller groupings
    - CONTENT: Regular text content, descriptions, details

    Common patterns:
    - Largest font (28pt+) at top = TITLE (not header)
    - Second largest bold (18-24pt) = Level 1 headers
    - Medium bold (14-18pt) = Level 2 headers
    - Small bold (12-14pt) = Level 3 headers
    - Regular text (10-14pt, not bold) = CONTENT
    """

    user_prompt = f"""Categorize these font styles found in the PowerPoint:

FONT STYLES (sorted by size):
{json.dumps(categories_data, indent=2)}

For each font style, determine if it's a TITLE, HEADER (with level 1-3), or CONTENT.
Consider the font size, boldness, frequency of use, and sample texts."""

    try:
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
            print(f"Size {cat_class.font_size}, Bold={cat_class.is_bold} -> "
                  f"{cat_class.classification} "
                  f"{'Level ' + str(cat_class.header_level) if cat_class.header_level else ''}")
            print(f"  Reasoning: {cat_class.reasoning}")
        print("================================\n")

        return font_mapping

    except Exception as e:
        print(f"Font categorization error: {e}")
        # Fallback heuristic
        font_mapping = {}
        for cat in font_categories:
            key = cat.key
            if cat.font_size >= 24 and cat.is_bold:
                font_mapping[key] = ("title", None)
            elif cat.font_size >= 18 and cat.is_bold:
                font_mapping[key] = ("header", 1)
            elif cat.font_size >= 14 and cat.is_bold:
                font_mapping[key] = ("header", 2)
            elif cat.is_bold:
                font_mapping[key] = ("header", 3)
            else:
                font_mapping[key] = ("content", None)
        return font_mapping
```

#### 4. Update Shape Classification to Use Font Mapping
**File**: `services/clustering.py` (update classify_shapes function)

```python
from services.font_analyzer import extract_font_categories

def classify_shapes(
    shapes: List[Shape],
    llm_client: LLMInterface
) -> Tuple[List[HeaderShape], List[ContentShape]]:
    """Classify shapes using pre-categorized font styles."""
    headers = []
    content_shapes = []
    title_shapes = []  # Track title separately

    # Filter to text shapes only
    text_shapes = [s for s in shapes if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']]

    # Prepare shapes data with font attributes
    shapes_data = []
    shape_lookup = {}  # Map shape_id to Shape object

    for s in text_shapes:
        shape_data = {
            'shape_id': s.shape_id,
            'name': s.name,
            'font_size': getattr(s, 'font_size', None),
            'bold': getattr(s, 'bold', None),
        }
        shapes_data.append(shape_data)
        shape_lookup[s.shape_id] = s

    # Phase 1: Extract font categories
    font_categories = extract_font_categories(shapes_data)

    # Phase 2: Get font categorization from LLM (one-time call)
    font_mapping = llm_client.categorize_font_styles(font_categories)

    # Phase 3: Apply categorization to all shapes
    unclassified = []

    for shape_data in shapes_data:
        shape = shape_lookup[shape_data['shape_id']]

        # Look up classification by font style
        if shape_data.get('font_size') is not None:
            key = (shape_data['font_size'], shape_data.get('bold', False))
            classification = font_mapping.get(key, ("content", None))

            if classification[0] == "title":
                # Skip titles - they're not headers
                title_shapes.append(shape)
                print(f"Shape {shape.shape_id} classified as TITLE: {shape.name[:30]}")
            elif classification[0] == "header":
                headers.append(HeaderShape(
                    shape=shape,
                    level=classification[1] or 2,
                    content=shape.name
                ))
                print(f"Shape {shape.shape_id} classified as HEADER L{classification[1]}: {shape.name[:30]}")
            else:
                content_shapes.append(ContentShape(
                    shape=shape,
                    content=shape.name
                ))
        else:
            # No font info - needs individual classification
            unclassified.append(shape)

    # Handle unclassified shapes (no font info)
    for shape in unclassified:
        # Simple fallback based on text length
        if len(shape.name) < 50:
            headers.append(HeaderShape(shape=shape, level=3, content=shape.name))
        else:
            content_shapes.append(ContentShape(shape=shape, content=shape.name))

    print(f"\nClassification Summary:")
    print(f"  Titles: {len(title_shapes)}")
    print(f"  Headers: {len(headers)} (L1: {sum(1 for h in headers if h.level==1)}, "
          f"L2: {sum(1 for h in headers if h.level==2)}, "
          f"L3: {sum(1 for h in headers if h.level==3)})")
    print(f"  Content: {len(content_shapes)}")
    print(f"  Unclassified: {len(unclassified)}\n")

    return headers, content_shapes
```

### Success Criteria:

#### Automated Verification:
- [ ] Font analyzer imports: `python -c "from services.font_analyzer import extract_font_categories, FontCategory"`
- [ ] Font categories extraction works: `python -c "from services.font_analyzer import extract_font_categories; shapes = [{'shape_id': 1, 'font_size': 14.0, 'bold': True, 'name': 'Test'}]; cats = extract_font_categories(shapes); print(len(cats))"`
- [ ] Font mapping works with LLM client

#### Manual Verification:
- [ ] All font styles are categorized in one LLM call
- [ ] Titles are correctly identified and excluded from headers
- [ ] Headers are assigned appropriate levels based on font patterns
- [ ] Console output shows the font categorization reasoning

---

## Phase 2: Implement Markdown-Based Tree Building with Fuzzy Matching

### Overview
Build a hierarchical tree by parsing the markdown structure and mapping PowerPoint shapes to it using fuzzy text matching.

### Changes Required:

#### 1. Create Markdown Parser and Tree Builder
**File**: `services/tree_builder.py`

```python
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Any
from difflib import SequenceMatcher
import re
from main import Shape, Schema, Fillable

@dataclass
class MarkdownSection:
    """Represents a section in the markdown with its hierarchy"""
    level: int  # 1, 2, or 3
    title: str
    content: List[str]  # Lines of content under this section
    children: List['MarkdownSection'] = None

    def __post_init__(self):
        if self.children is None:
            self.children = []

def parse_markdown_hierarchy(md_content: str) -> List[MarkdownSection]:
    """Parse markdown content into hierarchical sections."""
    lines = md_content.split('\n')
    root_sections = []
    section_stack = []  # Stack to track current section hierarchy
    current_content = []

    # Known Level 1 headers from the markdown
    level1_headers = {'Introduction', 'Background', 'Methods', 'Results', 'Discussion', 'References'}
    # Known Level 2 headers
    level2_headers = {'Research Questions:', 'Participants', 'Instrument', 'Administration',
                      'Conclusions', 'Recommendations', 'Research Question 1',
                      'Research Question 2', 'Research Question 3'}

    for line in lines:
        stripped = line.strip()

        # Check if this line is a header
        header_level = None
        header_text = None

        # Check against known headers
        if stripped in level1_headers:
            header_level = 1
            header_text = stripped
        elif stripped in level2_headers or stripped.startswith('Research Question'):
            header_level = 2
            header_text = stripped
        elif stripped and len(stripped) < 100 and ':' in stripped:
            # Potential Level 3 header
            header_level = 3
            header_text = stripped

        if header_level:
            # Save content to previous section if exists
            if section_stack and current_content:
                section_stack[-1].content = current_content
                current_content = []

            # Create new section
            new_section = MarkdownSection(level=header_level, title=header_text, content=[])

            # Find parent section
            while section_stack and section_stack[-1].level >= header_level:
                section_stack.pop()

            if section_stack:
                # Add as child to parent
                section_stack[-1].children.append(new_section)
            else:
                # Top-level section
                root_sections.append(new_section)

            section_stack.append(new_section)
        elif stripped:
            # Regular content line
            current_content.append(line)

    # Save final content
    if section_stack and current_content:
        section_stack[-1].content = current_content

    return root_sections

def fuzzy_match_text(text1: str, text2: str, threshold: float = 0.8) -> bool:
    """Check if two texts match using fuzzy string matching."""
    # Clean texts for comparison
    clean1 = ' '.join(text1.split()).lower()
    clean2 = ' '.join(text2.split()).lower()

    # Try exact substring match first
    if clean1 in clean2 or clean2 in clean1:
        return True

    # Use sequence matcher for fuzzy matching
    ratio = SequenceMatcher(None, clean1, clean2).ratio()
    return ratio >= threshold

def find_matching_shape(text: str, shapes: List[Shape], used_shapes: set) -> Optional[Shape]:
    """Find the best matching shape for given text."""
    best_match = None
    best_ratio = 0

    for shape in shapes:
        if shape.shape_id in used_shapes:
            continue
        if not shape.text:
            continue

        # Clean texts for comparison
        clean_text = ' '.join(text.split()).lower()
        clean_shape = ' '.join(shape.text.split()).lower()

        # Calculate similarity
        ratio = SequenceMatcher(None, clean_text, clean_shape).ratio()

        if ratio > best_ratio and ratio > 0.7:  # Threshold
            best_ratio = ratio
            best_match = shape

    if best_match:
        used_shapes.add(best_match.shape_id)

    return best_match

def build_tree_from_markdown(
    markdown_sections: List[MarkdownSection],
    shapes: List[Shape],
    font_mapping: Dict[Tuple[float, bool], Tuple[str, Optional[int]]]
) -> Schema:
    """Build Schema tree by mapping shapes to markdown structure."""
    used_shapes = set()

    def build_section_schema(section: MarkdownSection) -> Schema:
        """Recursively build Schema for a markdown section."""
        groups = []

        # Find shape for section header
        header_shape = find_matching_shape(section.title, shapes, used_shapes)

        # Process children sections
        if section.children:
            for child in section.children:
                child_schema = build_section_schema(child)
                groups.append(child_schema)

        # Process content lines
        for content_line in section.content:
            if content_line.strip():
                content_shape = find_matching_shape(content_line, shapes, used_shapes)
                if content_shape:
                    fillable = Fillable(
                        reason_fillable=f"Content for {section.title}",
                        shape=content_shape
                    )
                    groups.append(fillable)

        return Schema(
            group_description=section.title,
            groups=groups
        )

    # Build root schema from all top-level sections
    root_groups = []
    for section in markdown_sections:
        section_schema = build_section_schema(section)
        root_groups.append(section_schema)

    # Add any unmapped shapes as a separate group
    unmapped_shapes = [s for s in shapes if s.shape_id not in used_shapes
                      and s.text and s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']]

    if unmapped_shapes:
        unmapped_group = Schema(
            group_description="Unmapped Content",
            groups=[Fillable(reason_fillable="Could not map to markdown structure", shape=s)
                   for s in unmapped_shapes]
        )
        root_groups.append(unmapped_group)

    return Schema(
        group_description="Academic Help Seeking Poster",
        groups=root_groups
    )
```

#### 2. Create BFS Tree Construction Algorithm
**File**: `services/tree_builder.py` (add to above file)

```python
def build_tree_bfs(
    shapes: List[Shape],
    font_mapping: Dict[Tuple[float, bool], Tuple[str, Optional[int]]],
    md_content: str
) -> Schema:
    """
    Build hierarchical tree using BFS approach:
    1. Start with Level 1 headers as root nodes
    2. For each L1 header, find all L2 headers that belong to it
    3. For each L2 header, find all L3 headers and content that belong to it
    """

    # Categorize shapes by their font-based classification
    level1_headers = []
    level2_headers = []
    level3_headers = []
    content_shapes = []

    for shape in shapes:
        if not shape.text or shape.shape_type not in ['TEXT_BOX', 'PLACEHOLDER']:
            continue

        key = (shape.font_size, shape.bold if shape.bold is not None else False)
        classification = font_mapping.get(key, ('content', None))

        if classification[0] == 'header':
            if classification[1] == 1:
                level1_headers.append(shape)
            elif classification[1] == 2:
                level2_headers.append(shape)
            elif classification[1] == 3:
                level3_headers.append(shape)
        elif classification[0] == 'content':
            content_shapes.append(shape)

    print(f"Found: {len(level1_headers)} L1, {len(level2_headers)} L2, "
          f"{len(level3_headers)} L3, {len(content_shapes)} content shapes")

    # Parse markdown to understand structure
    markdown_sections = parse_markdown_hierarchy(md_content)

    # Build tree using markdown structure as guide
    used_shapes = set()
    root_groups = []

    # Process each Level 1 section
    for md_section in markdown_sections:
        # Find matching L1 header shape
        l1_shape = find_matching_shape(md_section.title, level1_headers, used_shapes)

        section_groups = []

        # Process L2 headers within this section
        for child_section in md_section.children:
            l2_shape = find_matching_shape(child_section.title, level2_headers, used_shapes)

            subsection_groups = []

            # Process L3 headers and content within L2 section
            for grandchild in child_section.children:
                l3_shape = find_matching_shape(grandchild.title, level3_headers, used_shapes)

                # Add content under L3
                content_groups = []
                for content_line in grandchild.content:
                    content_shape = find_matching_shape(content_line, content_shapes, used_shapes)
                    if content_shape:
                        content_groups.append(Fillable(
                            reason_fillable=f"Content under {grandchild.title}",
                            shape=content_shape
                        ))

                if content_groups:
                    subsection_groups.append(Schema(
                        group_description=grandchild.title,
                        groups=content_groups
                    ))

            # Add content directly under L2 (not under any L3)
            for content_line in child_section.content:
                content_shape = find_matching_shape(content_line, content_shapes, used_shapes)
                if content_shape:
                    subsection_groups.append(Fillable(
                        reason_fillable=f"Content under {child_section.title}",
                        shape=content_shape
                    ))

            if subsection_groups:
                section_groups.append(Schema(
                    group_description=child_section.title,
                    groups=subsection_groups
                ))

        # Add content directly under L1 (not under any L2)
        for content_line in md_section.content:
            content_shape = find_matching_shape(content_line, content_shapes, used_shapes)
            if content_shape:
                section_groups.append(Fillable(
                    reason_fillable=f"Content under {md_section.title}",
                    shape=content_shape
                ))

        if section_groups:
            root_groups.append(Schema(
                group_description=md_section.title,
                groups=section_groups
            ))

    # Handle unmapped shapes
    unmapped = [s for s in shapes if s.shape_id not in used_shapes
                and s.text and shape.shape_type in ['TEXT_BOX', 'PLACEHOLDER']]

    if unmapped:
        unmapped_fillables = [Fillable(reason_fillable="Unmapped shape", shape=s)
                             for s in unmapped]
        root_groups.append(Schema(
            group_description="Unmapped Content",
            groups=unmapped_fillables
        ))

    return Schema(
        group_description="Academic Help Seeking Poster",
        groups=root_groups
    )
```

### Success Criteria:

#### Automated Verification:
- [ ] Tree builder module imports: `python -c "from services.tree_builder import build_tree_bfs, parse_markdown_hierarchy"`
- [ ] Markdown parsing works: `python -c "from services.tree_builder import parse_markdown_hierarchy; sections = parse_markdown_hierarchy('Introduction\nSome content\nMethods\nMore content'); print(len(sections))"`
- [ ] Fuzzy matching works: `python -c "from services.tree_builder import fuzzy_match_text; print(fuzzy_match_text('Hello World', 'Hello World!'))"`

#### Manual Verification:
- [ ] Tree structure matches markdown hierarchy
- [ ] All Level 1 headers become top-level groups
- [ ] Content is correctly nested under appropriate headers
- [ ] Unmapped shapes are collected in a separate group

---

## Phase 2.5: Update Main to Use New Tree Building

### Overview
Update the main orchestration function to use the new font-based categorization and BFS tree building approach.

### Changes Required:

#### 1. Update hierarchy_to_schema Function
**File**: `main.py`
**Changes**: Replace the existing hierarchy_to_schema function

```python
import os
from services.font_analyzer import extract_font_categories
from services.llm_interface import LLMInterface
from services.tree_builder import build_tree_bfs

def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    """Build hierarchical tree using font-based categorization and BFS."""

    # 1. Load markdown content
    md_file = "slide_as_md.md"
    md_content = ""
    if os.path.exists(md_file):
        with open(md_file, "r") as f:
            md_content = f.read()
    else:
        print(f"Warning: {md_file} not found")
        return Schema(group_description="Error", groups=[])

    # 2. Extract font categories from shapes
    print("\n[Phase 1] Extracting font categories...")
    shapes_data = [
        {
            'shape_id': s.shape_id,
            'name': s.name,
            'font_size': s.font_size,
            'bold': s.bold,
            'text': s.text,
        }
        for s in shapes
        if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']
    ]

    font_categories = extract_font_categories(shapes_data)
    print(f"Found {len(font_categories)} unique font categories")

    # 3. Initialize LLM interface and categorize fonts
    print("\n[Phase 2] Categorizing font styles...")
    try:
        llm = LLMInterface(api_key=os.getenv("OPENAI_API_KEY"))
        font_mapping = llm.categorize_font_styles(font_categories)
    except ValueError as e:
        print(f"Warning: {e}, using fallback heuristics")
        # Fallback font mapping based on size
        font_mapping = {}
        for cat in font_categories:
            key = cat.key
            if cat.font_size >= 24 and cat.is_bold:
                font_mapping[key] = ("header", 1)
            elif cat.font_size >= 18 and cat.is_bold:
                font_mapping[key] = ("header", 2)
            elif cat.font_size >= 14 and cat.is_bold:
                font_mapping[key] = ("header", 3)
            else:
                font_mapping[key] = ("content", None)

    # 4. Build hierarchical tree using BFS
    print("\n[Phase 3] Building hierarchical tree...")
    root_schema = build_tree_bfs(shapes, font_mapping, md_content)

    # 5. Print tree structure
    print("\n[Phase 4] Tree structure:")
    print(json.dumps(schema_to_dict_for_llm(root_schema), indent=2))

    return root_schema
```

### Success Criteria:

#### Automated Verification:
- [ ] Main script runs without errors: `python main.py`
- [ ] Schema is generated: `python -c "from main import main; main()"`
- [ ] JSON output is valid: `python -c "from main import import_powerpoint, hierarchy_to_schema, schema_to_dict_for_llm; import json; shapes = import_powerpoint('poster.pptx'); schema = hierarchy_to_schema(shapes); print(json.dumps(schema_to_dict_for_llm(schema), indent=2))"`

#### Manual Verification:
- [ ] Output shows hierarchical structure with correct nesting
- [ ] Level 1 headers (Introduction, Methods, etc.) are top-level groups
- [ ] Content is properly nested under appropriate headers
- [ ] Tree structure matches the markdown file organization

---

## Phase 3: Testing and Validation

### Overview
Create comprehensive test suite to validate the tree building functionality.

### Changes Required:

#### 1. Create Test Script
**File**: `test_tree_builder.py`

```python
"""Test script for the complete tree building pipeline."""

import os
import json
from main import import_powerpoint, hierarchy_to_schema, schema_to_dict_for_llm

def test_tree_building():
    """Test the complete tree building workflow."""

    print("=" * 60)
    print("Tree Building Test")
    print("=" * 60)

    # Step 1: Import PowerPoint shapes
    print("\n[1] Importing PowerPoint shapes...")
    shapes = import_powerpoint("poster.pptx")
    print(f"   Imported {len(shapes)} shapes")

    # Filter to text shapes
    text_shapes = [s for s in shapes if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER'] and s.text]
    print(f"   Found {len(text_shapes)} text shapes")

    # Step 2: Build hierarchical tree
    print("\n[2] Building hierarchical tree...")
    root_schema = hierarchy_to_schema(shapes)

    # Step 3: Validate tree structure
    print("\n[3] Validating tree structure...")

    def count_nodes(schema, depth=0):
        """Count nodes at each depth level."""
        if isinstance(schema, Fillable):
            return {depth: 1}

        counts = {depth: 1}
        for group in schema.groups:
            sub_counts = count_nodes(group, depth + 1)
            for d, c in sub_counts.items():
                counts[d] = counts.get(d, 0) + c
        return counts

    node_counts = count_nodes(root_schema)
    print("   Tree depth distribution:")
    for depth, count in sorted(node_counts.items()):
        print(f"     Level {depth}: {count} nodes")

    # Step 4: Check for unmapped shapes
    print("\n[4] Checking shape coverage...")

    def collect_shape_ids(schema):
        """Collect all shape IDs in the tree."""
        if isinstance(schema, Fillable):
            return {schema.shape.shape_id}

        shape_ids = set()
        for group in schema.groups:
            shape_ids.update(collect_shape_ids(group))
        return shape_ids

    tree_shape_ids = collect_shape_ids(root_schema)
    all_text_shape_ids = {s.shape_id for s in text_shapes}

    mapped = len(tree_shape_ids)
    total = len(all_text_shape_ids)
    coverage = (mapped / total * 100) if total > 0 else 0

    print(f"   Shape coverage: {mapped}/{total} ({coverage:.1f}%)")

    unmapped = all_text_shape_ids - tree_shape_ids
    if unmapped:
        print(f"   WARNING: {len(unmapped)} unmapped shapes: {unmapped}")

    # Step 5: Save tree to file
    print("\n[5] Saving tree structure...")
    tree_dict = schema_to_dict_for_llm(root_schema)

    with open("tree_output.json", "w") as f:
        json.dump(tree_dict, f, indent=2)
    print("   Tree saved to tree_output.json")

    # Step 6: Print tree summary
    print("\n[6] Tree Summary:")

    def print_tree(schema, indent=0):
        """Print tree structure."""
        if isinstance(schema, Fillable):
            print("  " * indent + f"└─ Fillable: {schema.shape.text[:50]}...")
        else:
            desc = schema.group_description or "Root"
            print("  " * indent + f"├─ {desc} ({len(schema.groups)} items)")
            for group in schema.groups[:3]:  # Show first 3 items
                print_tree(group, indent + 1)
            if len(schema.groups) > 3:
                print("  " * (indent + 1) + f"... and {len(schema.groups) - 3} more")

    print_tree(root_schema)

    return root_schema

if __name__ == "__main__":
    test_tree_building()
```

### Success Criteria:

#### Automated Verification:
- [ ] Test script runs without errors: `python test_tree_builder.py`
- [ ] Tree structure is saved to tree_output.json
- [ ] Shape coverage is above 90%
- [ ] Tree depth does not exceed 3 levels

#### Manual Verification:
- [ ] Tree structure printed to console matches expected hierarchy
- [ ] All major sections (Introduction, Methods, Results, Discussion, References) appear as top-level groups
- [ ] Content is properly nested under headers
- [ ] No duplicate shapes in the tree

---

## Testing Strategy

### Unit Tests:
Create `tests/test_tree_builder.py`:
- Test markdown parsing with various structures
- Test fuzzy text matching accuracy
- Test tree construction logic
- Test shape categorization with mock font mappings

Create `tests/test_font_analyzer.py`:
- Test font category extraction
- Test font mapping generation

### Integration Tests:
- Test full pipeline with sample PowerPoint
- Test with missing markdown file
- Test with no API key (fallback mode)

### Manual Testing Steps:
1. Run `python test_phase1_5.py` to verify font categorization
2. Run `python test_tree_builder.py` to verify tree building
3. Check that tree_output.json contains properly nested structure
4. Verify all text elements from slide appear in output
5. Test with `OPENAI_API_KEY` set and unset

## Performance Considerations

- Font categorization happens once, reducing LLM API calls
- Fuzzy text matching allows for variations in text between PowerPoint and markdown
- BFS tree construction is O(n) where n is the number of shapes
- Tree traversal is depth-limited to 3 levels
- Markdown parsing happens once and guides the entire tree construction

## Migration Notes

- Phase 1.5 (font categorization) has been implemented and tested
- Existing Shape and Schema/Fillable dataclasses are compatible
- New tree_builder module to be created for BFS algorithm
- Main orchestration function needs updating to use new approach

## References

- Original specification provided by user
- PowerPoint shape extraction: python-pptx documentation
- OpenAI API: https://platform.openai.com/docs
- Fuzzy string matching: Python difflib.SequenceMatcher
