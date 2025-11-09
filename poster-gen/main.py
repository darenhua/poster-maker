from pptx import Presentation
import json
from dataclasses import dataclass

@dataclass
class Shape:
    name: str
    shape_id: int
    shape_type: str
    top: float
    left: float
    width: float
    height: float
    # Additional properties from python-pptx API
    rotation: float = 0.0 
    vertical_anchor: str = None 
    word_wrap: bool = None 
   
    font_size: float = None 
    bold: bool = None 
    font_color: str = None 
    font_fill: str = None 
    text: str = None 

# this breaks down the slide into logical groups of things that need to be researched
# a logical group is fillable itself, or contains things that are fillable.
@dataclass
class Schema:
    group_description: str
    groups: list


@dataclass
class Fillable:
    reason_fillable: str
    shape: Shape


def schema_to_dict_for_llm(schema):
    """Recursively serialize Schema dataclass to a dictionary suitable for JSON."""
    if hasattr(schema, 'reason_fillable'):  # It's a Fillable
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
                "rotation": schema.shape.rotation,
                "vertical_anchor": schema.shape.vertical_anchor,
                "word_wrap": schema.shape.word_wrap,
                "font_size": schema.shape.font_size,
                "bold": schema.shape.bold,
                "font_color": schema.shape.font_color,
                "font_fill": schema.shape.font_fill,
                "text": schema.shape.text,
            },
        }
    elif hasattr(schema, 'group_description'):  # It's a Schema
        return {
            "type": "schema",
            "group_description": schema.group_description,
            "groups": [schema_to_dict_for_llm(group) for group in schema.groups],
        }
    else:
        raise TypeError(f"Expected Schema or Fillable, got {type(schema)}: {schema}")
    
# import powerpoint code:
def import_powerpoint(file_path) -> list[Shape]:
    prs = Presentation(file_path)
    shapes = []
    for shape in prs.slides[0].shapes:
        # Extract rotation property (available on all shapes)
        rotation = shape.rotation if hasattr(shape, 'rotation') else 0.0
        
        # Extract text frame properties (only available on shapes with text)
        vertical_anchor = None
        word_wrap = None
        font_size = None
        bold = None
        font_color = None
        font_fill = None
        
        if hasattr(shape, 'text_frame'):
            vertical_anchor = str(shape.text_frame.vertical_anchor) if hasattr(shape.text_frame, 'vertical_anchor') and shape.text_frame.vertical_anchor is not None else None
            word_wrap = shape.text_frame.word_wrap if hasattr(shape.text_frame, 'word_wrap') else None
            text = shape.text_frame.text if hasattr(shape.text_frame, 'text') else None
            # Extract font properties from first paragraph/run if available
            if hasattr(shape.text_frame, 'paragraphs') and len(shape.text_frame.paragraphs) > 0:
                first_para = shape.text_frame.paragraphs[0]
                if hasattr(first_para, 'runs') and len(first_para.runs) > 0:
                    first_run = first_para.runs[0]
                    if hasattr(first_run, 'font'):
                        font = first_run.font
                        # Font size in points
                        if hasattr(font, 'size') and font.size is not None:
                            font_size = font.size.pt
                        # Bold property
                        if hasattr(font, 'bold'):
                            bold = font.bold
                        # Font color (RGB hex)
                        if hasattr(font, 'color') and hasattr(font.color, 'rgb'):
                            try:
                                font_color = str(font.color.rgb) if font.color.rgb is not None else None
                            except:
                                font_color = None
                        # Font fill type
                        if hasattr(font, 'fill') and hasattr(font.fill, 'type'):
                            try:
                                font_fill = str(font.fill.type) if font.fill.type is not None else None
                            except:
                                font_fill = None
        
        shapes.append(Shape(
            name=shape.name,
            shape_id=shape.shape_id,
            shape_type=str(shape.shape_type),
            top=shape.top,
            left=shape.left,
            width=shape.width,
            height=shape.height,
            rotation=rotation,
            vertical_anchor=vertical_anchor,
            word_wrap=word_wrap,
            font_size=font_size,
            bold=bold,
            font_color=font_color,
            font_fill=font_fill,
            text=text
        ))
        print(shape.name, shape.shape_type)
    
    return shapes

# ~remix by working on the powerpoint hierarchy:~

# turn powerpoint hierarchy into schema:
def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    """Build hierarchical tree from PowerPoint shapes using simple line-by-line markdown reading."""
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
    text_shapes = [s for s in shapes if s.shape_type.startswith('TEXT_BOX') or s.shape_type.startswith('PLACEHOLDER')]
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

    llm = LLMInterface(api_key=api_key, md_content=slides_as_md)
    font_mapping = llm.categorize_font_styles(font_categories)
    print("[3] Font categorization completed via LLM")
    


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


def pretty_print_font_categories(shapes: list[Shape]):
    """Pretty print all font categories and their associated text values."""
    from services.font_analyzer import extract_font_categories

    # Get only text shapes
    text_shapes = [s for s in shapes if s.shape_type.startswith('TEXT_BOX') or s.shape_type.startswith('PLACEHOLDER')]

    # Prepare shapes data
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

    # Extract font categories
    font_categories = extract_font_categories(shapes_data)

    # Group shapes by font category
    category_groups = {}
    for shape_data in shapes_data:
        key = (shape_data['font_size'], shape_data['bold'] if shape_data['bold'] is not None else False)
        if key not in category_groups:
            category_groups[key] = []
        category_groups[key].append(shape_data['text'])

    # Print results
    print("\n=== Font Categories and Text Values ===\n")
    for cat in font_categories:
        category_name = f"Font {cat.font_size}pt {'Bold' if cat.is_bold else 'Regular'}"
        key = (cat.font_size, cat.is_bold)

        print(f"<{category_name}>")
        if key in category_groups:
            for text in category_groups[key]:
                # Clean up text for display (limit to single line)
                display_text = text.replace('\n', ' ')[:100]
                print(f"  {display_text}")
        print(f"</{category_name}>\n")


def schema_to_research_tasks(schema: Schema) -> list[str]:
    # basically here, we want to traverse the tree that we just made
    # we want to use our shared multi agent markdown research file
    # so that we can get a flat list of research tasks, output types, associated with the fillables
    # then we can in parallel, answer the research tasks, where each fillable answer must have a matching output type
    pass

def answer_research_tasks(research_tasks: list[str]) -> list[str]:
    # basically here, we want to answer the research tasks in parallel
    # we want to use our shared multi agent markdown research file
    # so that we can get a flat list of research tasks, output types, associated with the fillables
    # then we can in parallel, answer the research tasks, where each fillable answer must have a matching output type
    pass

def fill_fillables(fillables: list[Fillable]) -> list[Fillable]:
    # basically here, we want to fill the fillables in parallel
    # we want to do this by finding the actual shape element, modifying it using python-pptx for each answered research task.
    pass

def main():
    prs = import_powerpoint("poster.pptx")
    pretty_print_font_categories(prs)
    # hierarchy_to_schema(prs)


if __name__ == "__main__":
    main()
