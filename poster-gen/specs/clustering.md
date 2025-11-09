# Hierarchical Semantic Clustering Implementation Plan

## Overview

This system transforms flat PowerPoint shape lists into a semantic tree structure (Schema/Fillable AST) using **bottom-up hierarchical agglomerative clustering** with LLM-guided semantic reasoning. The approach leverages rich JSON semantic context and markdown content to perform intelligent 3-layer clustering: individual shapes → sub-sections → sections → major groups.

**Core Strategy**: Start with atomic shape clusters, progressively merge based on spatial proximity and semantic similarity, using section headers as clustering anchors at multiple levels. The LLM performs classification and grouping decisions with full context, while deterministic spatial algorithms handle shape-to-JSON matching.

## Core Components

### 1. Module Architecture (Four-Layer Separation)

```
poster-gen/
├── main.py                    # Orchestration and entry point
├── matching.py                # Shape ↔ JSON block matching
├── clustering.py              # Hierarchical clustering logic
├── llm_interface.py          # OpenAI API integration
└── validation.py             # Tree validation and completeness checks
```

**Rationale**: Separates concerns by functional layer—spatial matching, semantic clustering, LLM operations, and validation are independently testable and maintainable.

---

### 2. Shape-to-JSON Block Matching (`matching.py`)

**Algorithm**: Area coverage with overlap ratio

```python
def match_shapes_to_blocks(
    shapes: list[Shape], 
    json_blocks: list[dict],
    slide_width: int,
    slide_height: int
) -> dict[int, dict]:
    """
    Match PowerPoint shapes to JSON semantic blocks using IoU threshold.
    
    Returns: {shape_id: matched_json_block} mapping
    """
```

**Steps**:
1. **Normalize coordinates to 0-1 range**:
   - PowerPoint: Convert EMUs/points → relative using `slide_width`, `slide_height`
   - JSON: Already in 0-1 format from `bbox['left']`, `bbox['top']`, `bbox['width']`, `bbox['height']`

2. **Calculate Intersection over Union (IoU)**:
   ```python
   def calculate_iou(shape_bbox, json_bbox):
       intersection_area = compute_intersection(shape_bbox, json_bbox)
       union_area = shape_bbox.area + json_bbox.area - intersection_area
       return intersection_area / union_area if union_area > 0 else 0
   ```

3. **Match with threshold = 0.5**:
   - For each shape, find JSON block with highest IoU
   - Accept match if IoU ≥ 0.5
   - Store matched block's semantic info (`type`, `content`, `confidence`)

4. **Handle unmatched shapes** (see Component 5)

**Output**: `MatchedShape` objects containing:
```python
@dataclass
class MatchedShape:
    shape: Shape
    json_block: dict | None      # Matched JSON block
    semantic_type: str | None     # "Section Header", "List Item", "Text", etc.
    content: str | None           # Extracted text content
    is_matched: bool
```

---

### 3. LLM-First Header Detection (`llm_interface.py`)

**Algorithm**: LLM-first classification with context

```python
def classify_shapes(
    shapes: list[MatchedShape],
    context: dict  # Contains MD content, spatial relationships
) -> tuple[list[HeaderShape], list[ContentShape]]:
    """
    Classify shapes as headers (→ group_description) or content (→ Fillable).
    Uses LLM as primary classifier with rich context.
    """
```

**Steps**:
1. **Prepare LLM context** for each shape:
   - Shape's matched JSON block content
   - Semantic type hint (if available)
   - Spatial position (top/middle/bottom of slide)
   - Surrounding shapes' content (within proximity threshold)
   - Full markdown context

2. **LLM prompt structure**:
   ```
   Given this PowerPoint slide about [topic from MD],
   classify the following text element:
   
   Content: "{shape.content}"
   Position: {normalized_position}
   Semantic Type: {shape.semantic_type}
   Nearby Elements: [{surrounding_content}]
   
   Is this a SECTION HEADER (category label) or CONTENT (category member)?
   If HEADER, what scope level? (major/sub-section/sub-sub-section)
   
   Respond in JSON: {
     "classification": "header" | "content",
     "header_level": 1 | 2 | 3 | null,
     "reasoning": "..."
   }
   ```

3. **Post-process classifications**:
   - Headers → `HeaderShape` with level (1=major section, 2=sub-section, 3=sub-sub)
   - Content → `ContentShape` ready for clustering
   - Validate: Headers should be short, positionally at cluster tops

4. **Fallback heuristics** (if LLM unavailable):
   - JSON block type == "Section Header" → header
   - Short text (<50 chars) + title case + colon → likely header
   - Otherwise → content

**Output**: Separated lists of headers and content shapes with hierarchy hints

---

### 4. Bottom-Up Hierarchical Agglomerative Clustering (`clustering.py`)

**Algorithm**: Hierarchical agglomerative clustering with spatial + semantic merging

```python
def build_hierarchy(
    headers: list[HeaderShape],
    content: list[ContentShape],
    llm_client: LLMInterface
) -> Schema:
    """
    Build 3-layer Schema tree using bottom-up clustering.
    """
```

**Three-Pass Architecture**:

#### **Pass 1: Bottom Layer (Content → Sub-sections)**
1. **Initialize**: Each `ContentShape` starts as atomic cluster
2. **Spatial grouping**:
   - Group content by proximity to level-3 headers (sub-sub-section anchors)
   - If no level-3 headers, use spatial proximity alone (e.g., vertical distance < threshold)
3. **LLM semantic validation**:
   ```python
   prompt = f"""
   Should these {len(cluster)} elements be grouped together?
   
   Elements:
   {format_cluster_content(cluster)}
   
   Context: They are near header "{header.content if header else 'N/A'}"
   Spatial arrangement: {describe_spatial_layout(cluster)}
   
   Return: {{"should_group": true/false, "reasoning": "..."}}
   """
   ```
4. **Create sub-sections**: 
   - Grouped clusters → `Schema(group_description=header.content, groups=[Fillable(...), ...])`
   - Each `Fillable` wraps original `ContentShape.shape` with `reason_fillable` from LLM

#### **Pass 2: Middle Layer (Sub-sections → Sections)**
1. **Input**: Sub-section Schema nodes from Pass 1
2. **Anchor to level-2 headers**: Group sub-sections under nearby section headers
3. **Spatial + semantic merge**:
   - Calculate centroid of each sub-section
   - Find nearest level-2 header
   - Ask LLM: "Do these sub-sections [{list sub_descriptions}] belong under section '{header.content}'?"
4. **Create sections**: `Schema(group_description=section_header, groups=[sub_schemas...])`

#### **Pass 3: Top Layer (Sections → Major Groups)**
1. **Input**: Section Schema nodes from Pass 2
2. **Anchor to level-1 headers**: Group sections under major headers
3. **LLM hierarchical reasoning**:
   ```python
   prompt = f"""
   Organize these sections into major groups:
   
   Sections: {[s.group_description for s in sections]}
   Available major headers: {[h.content for h in level_1_headers]}
   Slide topic: {extract_title_from_md()}
   
   Return JSON array of groups:
   [{{"major_header": "...", "section_descriptions": [...]}}]
   """
   ```
4. **Build root Schema**: `Schema(group_description=None, groups=[major_schemas...])`

**Key Merging Logic**:
- **Spatial similarity**: Euclidean distance between cluster centroids < threshold
- **Semantic similarity**: LLM evaluates if content themes align
- **Header anchoring**: Headers create hard boundaries for grouping

---

### 5. Unmapped Shape Handling (`clustering.py`)

**Algorithm**: Spatial proximity with LLM validation

```python
def assign_unmapped_shapes(
    unmapped: list[MatchedShape],
    root_schema: Schema,
    llm_client: LLMInterface
) -> Schema:
    """
    Assign shapes without JSON matches to appropriate Schema nodes.
    """
```

**Steps**:
1. **Find spatial candidates**:
   - For each unmapped shape, calculate distance to all existing Fillables in tree
   - Identify 3 nearest neighbors by centroid distance

2. **LLM placement decision**:
   ```python
   prompt = f"""
   This shape has no semantic match: "{unmapped.shape.name}"
   Position: {unmapped.shape.bbox}
   
   Nearest existing groups:
   - {group_1.group_description}: {preview_content(group_1)}
   - {group_2.group_description}: {preview_content(group_2)}
   - {group_3.group_description}: {preview_content(group_3)}
   
   Which group should this belong to? Or is it decorative/should be ignored?
   
   Return: {{"target_group": "..." | "ignore", "reasoning": "..."}}
   """
   ```

3. **Insert into tree**:
   - If target group found, append as new `Fillable` to that Schema's groups
   - If "ignore", log for manual review but don't add to tree
   - Ensure insertion maintains tree depth ≤ 3

4. **Re-validate completeness** (see Component 6)

---

### 6. Validation & Completeness (`validation.py`)

**Algorithm**: End-to-end validation pass

```python
def validate_schema_tree(
    root: Schema,
    original_shapes: list[Shape]
) -> ValidationReport:
    """
    Ensure tree completeness and correctness.
    """
```

**Checks**:
1. **Coverage**: Every non-header TEXT_BOX/PLACEHOLDER appears exactly once as Fillable
2. **Uniqueness**: No shape_id appears multiple times
3. **Depth**: Maximum tree depth = 3 (root → major → section → fillable)
4. **Non-empty nodes**: All Schema nodes have ≥1 child
5. **Type consistency**: All leaves are Fillables, all internal nodes are Schemas

**Output**: Report with pass/fail + specific violations for debugging

---

### 7. OpenAI API Integration (`llm_interface.py`)

**Implementation**:

```python
class LLMInterface:
    def __init__(self, api_key: str, model: str = "gpt-4"):
        self.client = openai.Client(api_key=api_key)
        self.model = model
    
    def classify_header_or_content(self, shape_context: dict) -> dict:
        """Single shape classification."""
        
    def validate_cluster_grouping(self, cluster_info: dict) -> dict:
        """Confirm if shapes should be grouped."""
    
    def assign_to_section(self, placement_context: dict) -> dict:
        """Decide which section an element belongs to."""
    
    def organize_into_hierarchy(self, sections_info: dict) -> dict:
        """Top-level organization into major groups."""
```

**Rate Limiting & Error Handling**:
- Implement exponential backoff for rate limits
- Cache responses by content hash to avoid duplicate calls
- Fallback to heuristics if API fails (with warnings)

**Estimated API Calls**: 20-50 per slide depending on complexity

---

### 8. Main Orchestration (`main.py`)

**Updated `hierarchy_to_schema` function**:

```python
def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    # 1. Load context files
    with open("slide_as_json.json") as f:
        json_blocks = json.load(f)["result"]["chunks"][0]["blocks"]
    with open("slide_as_md.md") as f:
        md_content = f.read()
    
    # 2. Get slide dimensions for normalization
    prs = Presentation("poster.pptx")
    slide = prs.slides[0]
    slide_width, slide_height = slide.width, slide.height
    
    # 3. Match shapes to JSON blocks
    matched_shapes = match_shapes_to_blocks(shapes, json_blocks, slide_width, slide_height)
    
    # 4. Classify headers vs content (LLM-first)
    llm = LLMInterface(api_key=os.getenv("OPENAI_API_KEY"))
    headers, content = classify_shapes(matched_shapes, {"md": md_content})
    
    # 5. Build hierarchy bottom-up
    root_schema = build_hierarchy(headers, content, llm)
    
    # 6. Handle unmapped shapes
    unmapped = [ms for ms in matched_shapes if not ms.is_matched]
    if unmapped:
        root_schema = assign_unmapped_shapes(unmapped, root_schema, llm)
    
    # 7. Validate
    report = validate_schema_tree(root_schema, shapes)
    if not report.is_valid:
        raise ValueError(f"Schema validation failed: {report.errors}")
    
    return root_schema
```

---

## Implementation Steps

1. **Setup module structure**: Create `matching.py`, `clustering.py`, `llm_interface.py`, `validation.py`

2. **Implement matching.py**:
   - Coordinate normalization functions
   - IoU calculation
   - `match_shapes_to_blocks()` function
   - `MatchedShape` dataclass

3. **Implement llm_interface.py**:
   - OpenAI client wrapper
   - Prompt templates for classification, grouping, placement
   - Response parsing and error handling
   - Caching layer

4. **Implement clustering.py**:
   - Header detection with LLM
   - Three-pass hierarchical clustering
   - Spatial similarity functions (centroid distance, bbox proximity)
   - `build_hierarchy()` main function
   - Unmapped shape assignment

5. **Implement validation.py**:
   - Tree traversal utilities
   - Coverage/uniqueness/depth checks
   - `ValidationReport` dataclass

6. **Update main.py**:
   - Rewrite `hierarchy_to_schema()` to orchestrate all components
   - Add error handling and logging
   - Environment variable for OpenAI API key

7. **Testing**:
   - Unit tests for matching (mock shapes and JSON blocks)
   - Integration test with provided `poster.pptx`, `slide_as_json.json`, `slide_as_md.md`
   - Validate output tree structure matches expected format

8. **Optimization**:
   - Add LLM response caching
   - Tune spatial thresholds (IoU, proximity distances)
   - Profile LLM call count and optimize prompts

---

## Key Design Decisions Summary

| Decision Point | Choice | Rationale |
|----------------|--------|-----------|
| **Clustering Algorithm** | Bottom-up hierarchical agglomerative | Discovers structure naturally, handles varied layouts, uses headers as anchors |
| **Matching Strategy** | Area coverage (IoU ≥ 0.5) | Robust to coordinate system differences, handles overlaps |
| **Header Detection** | LLM-first with context | Most accurate semantic classification, handles ambiguous cases |
| **Unmapped Shapes** | Spatial proximity + LLM validation | Ensures completeness while maintaining semantic correctness |
| **Module Organization** | Four-layer functional separation | Testability, maintainability, clear separation of concerns |
| **LLM Usage Pattern** | Context-rich classification at each decision point | Balances accuracy with reasonable API call volume (20-50/slide) |

---

This plan provides a comprehensive, implementable solution that transforms flat PowerPoint shapes into meaningful semantic hierarchies using the power of LLM reasoning combined with deterministic spatial algorithms.