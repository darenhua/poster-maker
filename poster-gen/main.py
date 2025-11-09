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
    rotation: float = 0.0  # Degrees of clockwise rotation
    vertical_anchor: str = None  # Vertical alignment of text (top, middle, bottom)
    word_wrap: bool = None  # Whether text wraps within shape bounds
    # Font properties from TextFrame/Font API
    font_size: float = None  # Font size in points
    bold: bool = None  # Whether text is bold
    font_color: str = None  # Font color as RGB hex string (e.g., "FF0000")
    font_fill: str = None  # Font fill type (e.g., "solid", "gradient")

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
                "rotation": schema.shape.rotation,
                "vertical_anchor": schema.shape.vertical_anchor,
                "word_wrap": schema.shape.word_wrap,
                "font_size": schema.shape.font_size,
                "bold": schema.shape.bold,
                "font_color": schema.shape.font_color,
                "font_fill": schema.shape.font_fill,
            },
        }
    else:
        return {
            "type": "schema",
            "group_description": schema.group_description,
            "groups": [schema_to_dict_for_llm(group) for group in schema.groups],
        }
    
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
            font_fill=font_fill
        ))
        print(shape.name, shape.shape_type)
    
    return shapes

# ~remix by working on the powerpoint hierarchy:~

# turn powerpoint hierarchy into schema:
def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    with open("slide_as_json.json", "r") as f:
        slides_as_json = f.read()
    with open("slide_as_md.md", "r") as f:
        slides_as_md = f.read()

    # basically in a bfs way, we want to pick out children of the current node:
    root_schema = Schema(groups=[], group_description="")
    for shape in shapes:
        if shape.shape_type == "group":
            root_schema.groups.append(hierarchy_to_schema(shape.children))
        else:
            root_schema.groups.append(Fillable(reason_fillable="", shape=shape))

    text = json.dumps(schema_to_dict_for_llm(root_schema))

    print(text)
    return root_schema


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
    hierarchy_to_schema(prs)
    print(prs)


if __name__ == "__main__":
    main()
