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
            "research_task": schema.research_task,
            "fillable_type": schema.type,
            "shape": {
                "name": schema.shape.name,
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
    
# import powerpoint code:
def import_powerpoint(file_path) -> list[Shape]:
    prs = Presentation("poster.pptx")
    shapes = [Shape(name=shape.name, shape_id=shape.shape_id, shape_type=shape.shape_type, top=shape.top, left=shape.left, width=shape.width, height=shape.height) for shape in prs.slides[0].shapes]
    for shape in shapes:
        print(shape.name, shape.shape_type)
    return shapes

# ~remix by working on the powerpoint hierarchy:~

# turn powerpoint hierarchy into schema:
def hierarchy_to_schema(shapes: list[Shape]) -> Schema:
    with open("slides_as_json.json", "r") as f:
        slides_as_json = f.read()
    with open("slides_as_md.md", "r") as f:
        slides_as_md = f.read()

    # basically in a bfs way, we want to pick out children of the current node:
    root_schema = Schema(groups=[])
    for shape in shapes:
        if shape.shape_type == "group":
            root_schema.groups.append(hierarchy_to_schema(shape.children))
        else:
            root_schema.groups.append(Fillable(research_task="", type="", shape=shape))

    text = json.dumps(schema_to_dict_for_llm(root_schema))

    print(text)
    return root_schema


def schema_to_research_tasks(schema: Schema) -> list[str]:
    # basically here, we want to traverse the tree that we just made
    # we want to use our shared multi agent markdown research file
    # so that we can get a flat list of research tasks, output types, associated with the fillables
    # then we can in parallel, answer the research tasks, where each fillable answer must have a matching output type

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
