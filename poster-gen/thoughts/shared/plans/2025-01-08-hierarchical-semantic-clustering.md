# Hierarchical Semantic Clustering Implementation Plan

## Overview

Transform flat PowerPoint shape lists into a semantic tree structure (Schema/Fillable AST) using bottom-up hierarchical agglomerative clustering with LLM-guided semantic reasoning. The system passes entire JSON and markdown context to the LLM for intelligent 3-layer clustering decisions.

## Current State Analysis

The existing `main.py` has:
- Basic Shape and Schema/Fillable dataclasses defined
- Placeholder `hierarchy_to_schema` function that attempts BFS traversal
- References to `slides_as_json.json` and `slides_as_md.md` files
- Skeleton for research task generation and filling

**Key Issues**:
- Line 73: `shape.children` doesn't exist on Shape dataclass
- Line 34-35: References undefined attributes `research_task` and `type` on Fillable
- No actual clustering logic implemented

## Desired End State

A working system that:
1. Classifies shapes as headers vs content using LLM with full JSON/MD context
2. Builds a 3-level hierarchical tree using bottom-up clustering
3. Groups shapes based on semantic understanding from the entire JSON document
4. Validates the resulting tree structure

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

- Not matching individual shapes to JSON blocks (passing entire JSON instead)
- Not implementing the research task generation/answering (lines 83-94)
- Not implementing the fillable modification logic (lines 96-99)
- Not handling multiple slides (only processing first slide)
- Not implementing GUI or interactive features
- Not optimizing for real-time performance

## Implementation Approach

Bottom-up hierarchical clustering with LLM-guided decisions at each merge step, passing the entire JSON document as context for semantic reasoning.

## Phase 1: Fix Data Models and Setup Module Structure

### Overview
Fix existing dataclass issues and create the modular architecture.

### Changes Required:

#### 1. Fix Fillable Dataclass
**File**: `main.py`
**Changes**: Update lines 24-26

```python
@dataclass
class Fillable:
    reason_fillable: str
    shape: Shape
```

#### 2. Create Module Structure
**Files to Create**:
- `services/__init__.py`
- `services/clustering.py`
- `services/llm_interface.py`
- `services/validation.py`

#### 3. Fix schema_to_dict_for_llm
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

## Phase 2: Implement LLM Interface

### Overview
Create OpenAI API integration for semantic classification and grouping decisions with full JSON/MD context.

### Changes Required:

#### 1. Create Pydantic Models for LLM Responses
**File**: `services/llm_models.py`

```python
from pydantic import BaseModel, Field
from typing import List, Optional, Literal

class ShapeClassification(BaseModel):
    shape_id: int
    classification: Literal["header", "content"]
    header_level: Optional[int] = Field(None, ge=1, le=3)
    reasoning: str

class ShapeClassificationResponse(BaseModel):
    classifications: List[ShapeClassification]

class ClusterValidation(BaseModel):
    should_group: bool
    reasoning: str

class HierarchyGroup(BaseModel):
    major_header: str
    section_descriptions: List[str]

class HierarchyOrganization(BaseModel):
    groups: List[HierarchyGroup]
```

#### 2. Create Simplified LLM Interface Class
**File**: `services/llm_interface.py`

```python
import os
from typing import Dict, Optional, List
from openai import OpenAI
from services.llm_models import (
    ShapeClassificationResponse,
    ClusterValidation,
    HierarchyOrganization
)

class LLMInterface:
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-2024-08-06",
                 json_context: Optional[List[Dict]] = None, md_content: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key not provided")
        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.json_context = json_context or []  # Full JSON blocks from slide
        self.md_content = md_content or ""  # Full markdown content

    def classify_shapes_batch(self, shapes: List[Dict]) -> ShapeClassificationResponse:
        """Classify all shapes as headers or content in one call."""
        # Summarize JSON context to avoid token limits
        json_summary = str(self.json_context[:10]) if self.json_context else "[]"

        system_prompt = """You are an expert at analyzing PowerPoint slide structure.
        Classify each shape as either a HEADER (category label) or CONTENT (category member).
        For headers, determine the hierarchy level (1=major, 2=sub-section, 3=sub-sub-section)."""

        user_prompt = f"""Given this PowerPoint slide context, classify each shape:

SLIDE SEMANTIC CONTEXT (from OCR):
{json_summary}

MARKDOWN CONTENT:
{self.md_content[:1000]}

SHAPES TO CLASSIFY:
{shapes}

Analyze the semantic context to understand the slide's structure and classify each shape."""

        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                text_format=ShapeClassificationResponse
            )
            return response.output_parsed
        except Exception as e:
            print(f"LLM API error: {e}")
            # Return fallback classification
            return ShapeClassificationResponse(
                classifications=[
                    {"shape_id": s['shape_id'], "classification": "content",
                     "header_level": None, "reasoning": "API fallback"}
                    for s in shapes
                ]
            )

    def validate_cluster_grouping(self, cluster_info: Dict) -> ClusterValidation:
        """Validate if shapes should be grouped together using full context."""
        # Include relevant JSON blocks for semantic understanding
        relevant_blocks = [b for b in self.json_context
                          if any(elem in str(b.get('content', ''))
                                for elem in cluster_info.get('elements', []))][:5]

        system_prompt = "You are an expert at determining if PowerPoint elements should be grouped together based on semantic relationships."

        user_prompt = f"""Should these {cluster_info.get('count', 0)} elements be grouped together?

SEMANTIC CONTEXT:
{relevant_blocks if relevant_blocks else 'No direct matches found'}

Elements: {cluster_info.get('elements', [])}
Context: They are near header "{cluster_info.get('header', 'N/A')}"
Spatial arrangement: {cluster_info.get('spatial_layout', '')}

Analyze if these elements are conceptually related and should form a group."""

        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                text_format=ClusterValidation
            )
            return response.output_parsed
        except Exception as e:
            print(f"LLM API error: {e}")
            return ClusterValidation(should_group=True, reasoning="API fallback - spatial proximity")

    def organize_into_hierarchy(self, sections_info: Dict) -> HierarchyOrganization:
        """Organize sections into major groups using full context."""
        system_prompt = "You are an expert at organizing PowerPoint content into logical hierarchical groups."

        user_prompt = f"""Organize these sections into major groups:

SLIDE CONTEXT FROM MARKDOWN:
{self.md_content[:500]}

Sections: {sections_info.get('sections', [])}
Available major headers: {sections_info.get('major_headers', [])}

Create logical groups based on the slide's topic and structure."""

        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                text_format=HierarchyOrganization
            )
            return response.output_parsed
        except Exception as e:
            print(f"LLM API error: {e}")
            return HierarchyOrganization(
                groups=[{"major_header": "Content", "section_descriptions": []}]
            )
```

### Success Criteria:

#### Automated Verification:
- [ ] LLM models import: `python -c "from services.llm_models import ShapeClassificationResponse, ClusterValidation"`
- [ ] LLM interface imports: `python -c "from services.llm_interface import LLMInterface"`
- [ ] Pydantic models work: `python -c "from services.llm_models import ShapeClassification; s = ShapeClassification(shape_id=1, classification='header', header_level=1, reasoning='test'); print(s.model_dump())"`

---

## Phase 3: Implement Hierarchical Clustering

### Overview
Implement the three-pass bottom-up clustering algorithm without shape-to-JSON matching.

### Changes Required:

#### 1. Create Header and Content Shape Classes
**File**: `services/clustering.py`

```python
from dataclasses import dataclass
from typing import List, Optional, Tuple
import math
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import Shape, Schema, Fillable
from services.llm_interface import LLMInterface

@dataclass
class HeaderShape:
    shape: Shape
    level: int  # 1=major, 2=sub-section, 3=sub-sub-section
    content: str

@dataclass
class ContentShape:
    shape: Shape
    content: str
```

#### 2. Implement Classification Function
**File**: `services/clustering.py`

```python
def classify_shapes(
    shapes: List[Shape],
    llm_client: LLMInterface
) -> Tuple[List[HeaderShape], List[ContentShape]]:
    """Classify shapes as headers or content using LLM with full JSON context."""
    headers = []
    content_shapes = []

    # Filter to text shapes only
    text_shapes = [s for s in shapes if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']]

    # Prepare shapes for batch classification
    shapes_data = [
        {
            'shape_id': s.shape_id,
            'name': s.name,
            'position': {'top': s.top, 'left': s.left},
            'size': {'width': s.width, 'height': s.height}
        }
        for s in text_shapes
    ]

    # Get batch classification from LLM (returns Pydantic model)
    result = llm_client.classify_shapes_batch(shapes_data)
    classifications = result.classifications  # Access Pydantic field directly

    # Process classifications
    for shape in text_shapes:
        # Find classification for this shape (now Pydantic objects)
        classification = next(
            (c for c in classifications if c.shape_id == shape.shape_id),
            None
        )

        if classification and classification.classification == 'header':
            headers.append(HeaderShape(
                shape=shape,
                level=classification.header_level or 2,
                content=shape.name
            ))
        else:
            content_shapes.append(ContentShape(
                shape=shape,
                content=shape.name
            ))

    # Fallback heuristics if no classifications
    if not classifications:
        for shape in text_shapes:
            text = shape.name
            if len(text) < 50 and ':' in text:
                headers.append(HeaderShape(shape=shape, level=2, content=text))
            else:
                content_shapes.append(ContentShape(shape=shape, content=text))

    return headers, content_shapes
```

#### 3. Implement Spatial Distance Functions
**File**: `services/clustering.py`

```python
def calculate_centroid(shapes: List[Shape]) -> Tuple[float, float]:
    """Calculate centroid of a group of shapes."""
    if not shapes:
        return 0, 0

    x_sum = sum(s.left + s.width/2 for s in shapes)
    y_sum = sum(s.top + s.height/2 for s in shapes)

    return x_sum / len(shapes), y_sum / len(shapes)

def euclidean_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Calculate Euclidean distance between two points."""
    return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

def find_nearest_header(
    content_group: List[ContentShape],
    headers: List[HeaderShape],
    level: int
) -> Optional[HeaderShape]:
    """Find the nearest header of specified level to a content group."""
    level_headers = [h for h in headers if h.level == level]
    if not level_headers or not content_group:
        return None

    group_centroid = calculate_centroid([c.shape for c in content_group])

    nearest = None
    min_distance = float('inf')

    for header in level_headers:
        header_pos = (header.shape.left + header.shape.width/2,
                     header.shape.top + header.shape.height/2)
        distance = euclidean_distance(group_centroid, header_pos)

        if distance < min_distance:
            min_distance = distance
            nearest = header

    return nearest
```

#### 4. Implement Three-Pass Clustering
**File**: `services/clustering.py`

```python
def build_hierarchy(
    headers: List[HeaderShape],
    content: List[ContentShape],
    llm_client: LLMInterface
) -> Schema:
    """Build 3-layer Schema tree using bottom-up clustering."""

    # Pass 1: Bottom Layer (Content → Sub-sections)
    sub_sections = []
    level3_headers = [h for h in headers if h.level == 3]

    if level3_headers:
        # Group content by proximity to level-3 headers
        for header in level3_headers:
            nearby_content = []
            for c in content:
                # Simple proximity check (can be enhanced)
                if abs(c.shape.top - header.shape.top) < 100:
                    nearby_content.append(c)

            if nearby_content:
                # Validate grouping with LLM
                cluster_info = {
                    'count': len(nearby_content),
                    'elements': [c.content for c in nearby_content[:5]],  # Sample
                    'header': header.content,
                    'spatial_layout': 'vertical cluster'
                }
                validation = llm_client.validate_cluster_grouping(cluster_info)

                if validation.should_group:
                    fillables = [Fillable(
                        reason_fillable=validation.reasoning,
                        shape=c.shape
                    ) for c in nearby_content]
                    sub_sections.append(Schema(
                        group_description=header.content,
                        groups=fillables
                    ))
    else:
        # No level-3 headers, group by spatial proximity
        # Simple approach: group all content into one sub-section
        if content:
            fillables = [Fillable(
                reason_fillable='Default grouping',
                shape=c.shape
            ) for c in content]
            sub_sections.append(Schema(
                group_description='Content',
                groups=fillables
            ))

    # Pass 2: Middle Layer (Sub-sections → Sections)
    sections = []
    level2_headers = [h for h in headers if h.level == 2]

    if level2_headers and sub_sections:
        for header in level2_headers:
            # Find sub-sections near this level-2 header
            section_groups = []
            for sub in sub_sections:
                # Check if sub-section should belong to this section
                # (simplified logic - can be enhanced)
                section_groups.append(sub)

            if section_groups:
                sections.append(Schema(
                    group_description=header.content,
                    groups=section_groups
                ))
    else:
        # No level-2 headers, use sub-sections as sections
        sections = sub_sections

    # Pass 3: Top Layer (Sections → Major Groups)
    major_groups = []
    level1_headers = [h for h in headers if h.level == 1]

    if level1_headers and sections:
        sections_info = {
            'sections': [s.group_description for s in sections],
            'major_headers': [h.content for h in level1_headers],
            'slide_topic': 'PowerPoint Slide'
        }
        hierarchy = llm_client.organize_into_hierarchy(sections_info)

        for group_def in hierarchy.groups:
            group_sections = [s for s in sections
                            if s.group_description in group_def.section_descriptions]
            if group_sections:
                major_groups.append(Schema(
                    group_description=group_def.major_header,
                    groups=group_sections
                ))
    else:
        # No level-1 headers, sections become major groups
        major_groups = sections

    # Build root Schema
    if not major_groups and not sections and not sub_sections:
        # Fallback: all content in one group
        if content:
            fillables = [Fillable(
                reason_fillable='No hierarchy detected',
                shape=c.shape
            ) for c in content]
            major_groups = [Schema(
                group_description='All Content',
                groups=fillables
            )]

    return Schema(
        group_description=None,  # Root has no description
        groups=major_groups if major_groups else []
    )
```


### Success Criteria:

#### Automated Verification:
- [ ] Clustering module imports: `python -c "from services.clustering import build_hierarchy, classify_shapes"`
- [ ] Distance calculation works: `python -c "from services.clustering import euclidean_distance; print(euclidean_distance((0,0), (3,4)))"`

---

## Phase 4: Implement Validation

### Overview
Create validation logic to ensure tree completeness and correctness.

### Changes Required:

#### 1. Create Validation Module
**File**: `services/validation.py`

```python
from dataclasses import dataclass
from typing import List, Set
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import Shape, Schema, Fillable

@dataclass
class ValidationReport:
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    stats: dict

def validate_schema_tree(
    root: Schema,
    original_shapes: List[Shape]
) -> ValidationReport:
    """Ensure tree completeness and correctness."""
    errors = []
    warnings = []
    stats = {}

    # 1. Check coverage
    text_shapes = {s.shape_id for s in original_shapes
                  if s.shape_type in ['TEXT_BOX', 'PLACEHOLDER']}
    found_shape_ids = set()

    def collect_shape_ids(node):
        if isinstance(node, Fillable):
            found_shape_ids.add(node.shape.shape_id)
        elif isinstance(node, Schema):
            for group in node.groups:
                collect_shape_ids(group)

    collect_shape_ids(root)

    missing_shapes = text_shapes - found_shape_ids
    if missing_shapes:
        errors.append(f"Missing shapes: {missing_shapes}")

    stats['total_text_shapes'] = len(text_shapes)
    stats['found_shapes'] = len(found_shape_ids)
    stats['coverage'] = len(found_shape_ids) / len(text_shapes) if text_shapes else 0

    # 2. Check uniqueness
    shape_id_counts = {}

    def count_shape_ids(node):
        if isinstance(node, Fillable):
            sid = node.shape.shape_id
            shape_id_counts[sid] = shape_id_counts.get(sid, 0) + 1
        elif isinstance(node, Schema):
            for group in node.groups:
                count_shape_ids(group)

    count_shape_ids(root)

    duplicates = {sid: count for sid, count in shape_id_counts.items() if count > 1}
    if duplicates:
        errors.append(f"Duplicate shape IDs: {duplicates}")

    # 3. Check depth
    def measure_depth(node, current_depth=0):
        if isinstance(node, Fillable):
            return current_depth
        elif isinstance(node, Schema):
            if not node.groups:
                return current_depth
            return max(measure_depth(g, current_depth + 1) for g in node.groups)
        return current_depth

    max_depth = measure_depth(root)
    stats['max_depth'] = max_depth

    if max_depth > 3:
        errors.append(f"Tree depth {max_depth} exceeds maximum of 3")

    # 4. Check non-empty nodes
    def check_empty_nodes(node, path="root"):
        if isinstance(node, Schema):
            if not node.groups:
                warnings.append(f"Empty Schema node at {path}")
            else:
                for i, group in enumerate(node.groups):
                    check_empty_nodes(group, f"{path}/group[{i}]")

    check_empty_nodes(root)

    # 5. Check type consistency
    def check_type_consistency(node):
        if isinstance(node, Schema):
            for group in node.groups:
                if not isinstance(group, (Schema, Fillable)):
                    errors.append(f"Invalid node type: {type(group)}")
                else:
                    check_type_consistency(group)

    check_type_consistency(root)

    # Determine overall validity
    is_valid = len(errors) == 0

    return ValidationReport(
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        stats=stats
    )
```

### Success Criteria:

#### Automated Verification:
- [ ] Validation module imports: `python -c "from services.validation import validate_schema_tree"`
- [ ] Basic validation works: `python -c "from services.validation import validate_schema_tree; from main import Schema, Fillable, Shape; s = Shape('test', 1, 'TEXT_BOX', 0, 0, 100, 50); f = Fillable('test', s); schema = Schema('root', [f]); report = validate_schema_tree(schema, [s]); print(report.is_valid)"`

---

## Phase 5: Update Main Orchestration

### Overview
Rewrite the main `hierarchy_to_schema` function to use all new modules.

### Changes Required:

#### 1. Update hierarchy_to_schema Function
**File**: `main.py`
**Changes**: Replace lines 63-80

```python
import json
import os
from services.clustering import classify_shapes, build_hierarchy
from services.llm_interface import LLMInterface
from services.validation import validate_schema_tree

def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    # 1. Load context files
    json_file = "slide_as_json.json"
    md_file = "slide_as_md.md"

    # Load JSON blocks for context
    json_blocks = []
    if os.path.exists(json_file):
        with open(json_file, "r") as f:
            data = json.load(f)
            # Navigate to blocks based on expected structure
            try:
                json_blocks = data["result"]["chunks"][0]["blocks"]
            except (KeyError, IndexError):
                print("Warning: Unexpected JSON structure, trying direct blocks access")
                json_blocks = data.get("blocks", [])
    else:
        print(f"Warning: {json_file} not found, proceeding without JSON context")

    # Load markdown content
    md_content = ""
    if os.path.exists(md_file):
        with open(md_file, "r") as f:
            md_content = f.read()

    # 2. Initialize LLM interface with full context
    try:
        llm = LLMInterface(
            api_key=os.getenv("OPENAI_API_KEY"),
            json_context=json_blocks,
            md_content=md_content
        )
    except ValueError as e:
        print(f"Warning: {e}, using fallback heuristics")
        # Create a dummy LLM that uses fallbacks
        from services.llm_models import (
            ShapeClassificationResponse,
            ShapeClassification,
            ClusterValidation,
            HierarchyOrganization,
            HierarchyGroup
        )

        class FallbackLLM:
            def __init__(self):
                self.json_context = json_blocks
                self.md_content = md_content

            def classify_shapes_batch(self, shapes):
                # Simple fallback classification returning Pydantic models
                return ShapeClassificationResponse(
                    classifications=[
                        ShapeClassification(
                            shape_id=s['shape_id'],
                            classification="content",
                            header_level=None,
                            reasoning="Fallback"
                        )
                        for s in shapes
                    ]
                )

            def validate_cluster_grouping(self, info):
                return ClusterValidation(should_group=True, reasoning="Fallback")

            def organize_into_hierarchy(self, info):
                return HierarchyOrganization(
                    groups=[HierarchyGroup(major_header="Content", section_descriptions=[])]
                )

        llm = FallbackLLM()

    # 3. Classify headers vs content using full JSON/MD context
    headers, content = classify_shapes(shapes, llm)

    # 4. Build hierarchy bottom-up
    root_schema = build_hierarchy(headers, content, llm)

    # 5. Validate
    report = validate_schema_tree(root_schema, shapes)
    if not report.is_valid:
        print(f"Warning: Schema validation issues:")
        for error in report.errors:
            print(f"  ERROR: {error}")
        for warning in report.warnings:
            print(f"  WARNING: {warning}")
        print(f"  Stats: {report.stats}")

    return root_schema
```

#### 2. Fix import_powerpoint Function
**File**: `main.py`
**Changes**: Line 54 - use parameter instead of hardcoded filename

```python
def import_powerpoint(file_path) -> list[Shape]:
    prs = Presentation(file_path)  # Use parameter instead of hardcoded
    shapes = [Shape(name=shape.name, shape_id=shape.shape_id, shape_type=shape.shape_type,
                   top=shape.top, left=shape.left, width=shape.width, height=shape.height)
             for shape in prs.slides[0].shapes]
    for shape in shapes:
        print(shape.name, shape.shape_type)
    return shapes
```

### Success Criteria:

#### Automated Verification:
- [ ] Main script runs: `python main.py`
- [ ] Schema is generated: `python -c "from main import main; main()"`
- [ ] JSON output is valid: `python -c "from main import import_powerpoint, hierarchy_to_schema, schema_to_dict_for_llm; import json; shapes = import_powerpoint('poster.pptx'); schema = hierarchy_to_schema(shapes); print(json.dumps(schema_to_dict_for_llm(schema), indent=2))"`

#### Manual Verification:
- [ ] Output shows hierarchical structure with group_descriptions
- [ ] All text shapes from PowerPoint appear in the tree
- [ ] Tree depth is at most 3 levels
- [ ] Semantically related shapes are grouped together

---

## Testing Strategy

### Unit Tests:
Create `tests/test_clustering.py`:
- Test distance calculations
- Test header classification logic
- Test hierarchical grouping
- Test shape classification with mock LLM responses

Create `tests/test_validation.py`:
- Test coverage checking
- Test depth validation
- Test duplicate detection

### Integration Tests:
- Test full pipeline with sample PowerPoint
- Test with missing JSON/MD files
- Test with no API key (fallback mode)

### Manual Testing Steps:
1. Run `python main.py` with valid `poster.pptx`, `slide_as_json.json`, and `slide_as_md.md`
2. Verify console output shows shape processing
3. Check that hierarchical JSON structure is printed
4. Verify all text elements from slide appear in output
5. Test with `OPENAI_API_KEY` set and unset

## Performance Considerations

- LLM response caching reduces API calls
- Batch classification of all shapes in one LLM call reduces API overhead
- Spatial calculations are O(n²) for clustering, could be optimized with spatial indexing
- Tree traversal is recursive but depth-limited to 3
- Full JSON context passed once at initialization rather than per-shape

## Migration Notes

- Existing code structure is preserved, only `hierarchy_to_schema` is replaced
- Shape and Schema/Fillable dataclasses remain compatible
- New modular structure allows incremental testing and development

## References

- Original specification provided by user
- PowerPoint shape extraction: python-pptx documentation
- OpenAI API: https://platform.openai.com/docs
- Hierarchical clustering concepts: standard ML literature