from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
    AgentDefinition,
    tool,
    create_sdk_mcp_server,
    AssistantMessage,
    TextBlock
)
from openai import OpenAI
import asyncio
from typing import Any
from pptx import Presentation
import json
from dataclasses import dataclass
from difflib import SequenceMatcher
import re
# from pptx2md import convert, ConversionConfig
from pathlib import Path
import zipfile
import os
import shutil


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


def unzip_pptx(pptx_path: str, extract_to: str = None) -> str:
    """
    Unzip a PPTX file to access its internal XML structure.

    PPTX files are ZIP archives containing:
    - [Content_Types].xml - content type definitions
    - _rels/ - relationship definitions
    - ppt/ - presentation content
      - slides/ - individual slide XML files
      - slideLayouts/ - layout templates
      - slideMasters/ - master slides
      - media/ - embedded images and media
      - theme/ - theme definitions
    - docProps/ - document properties

    Args:
        pptx_path: Path to the PPTX file
        extract_to: Directory to extract to. If None, creates a directory
                   named '{pptx_filename}_extracted' in the same location

    Returns:
        Path to the extraction directory
    """
    pptx_path = Path(pptx_path)

    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX file not found: {pptx_path}")

    if not zipfile.is_zipfile(pptx_path):
        raise ValueError(f"File is not a valid ZIP/PPTX file: {pptx_path}")

    # Determine extraction directory
    if extract_to is None:
        extract_to = pptx_path.parent / f"{pptx_path.stem}_extracted"
    else:
        extract_to = Path(extract_to)

    # Remove existing extraction directory if it exists
    if extract_to.exists():
        shutil.rmtree(extract_to)

    # Create extraction directory
    extract_to.mkdir(parents=True, exist_ok=True)

    # Extract the PPTX file
    with zipfile.ZipFile(pptx_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)

    print(f"Extracted PPTX to: {extract_to}")
    print("\nDirectory structure:")
    for root, dirs, files in os.walk(extract_to):
        level = root.replace(str(extract_to), '').count(os.sep)
        indent = ' ' * 2 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = ' ' * 2 * (level + 1)
        for file in files[:5]:  # Limit files shown per directory
            print(f"{subindent}{file}")
        if len(files) > 5:
            print(f"{subindent}... and {len(files) - 5} more files")

    return str(extract_to)


def normalize_text(text: str) -> str:
    """Normalize text for comparison."""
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


# Define custom tools with @tool decorator
@tool("find_shape_id", "Find the most likely shape id of a powerpoint element by fuzzy matching the contents of the text of that shape.", {"text": str})
async def find_shape_id(args: dict[str, Any]) -> dict[str, Any]:
    """
    Find the shape_id with the highest confidence match for the given text.

    Args:
        args: Dictionary containing:
            - text: The text to search for in shape text properties

    Returns:
        Dictionary with shape_id and confidence score of the best match
    """
    try:
        search_text = args.get("text", "")
        if not search_text:
            return {
                "content": [{
                    "type": "text",
                    "text": "Error: No text provided to search for"
                }],
                "is_error": True
            }

        # Load shapes from PowerPoint file
        pptx_path = "poster.pptx"
        shapes = import_powerpoint(pptx_path)

        # Find best match
        best_match = None
        best_score = 0.0

        for shape in shapes:
            if shape.text:
                similarity = calculate_similarity(search_text, shape.text)
                if similarity > best_score:
                    best_score = similarity
                    best_match = shape

        if best_match is None:
            return {
                "content": [{
                    "type": "text",
                    "text": f"No shapes found with text content matching '{search_text}'"
                }]
            }

        # Build detailed response
        response_text = f"Found best match:\n"
        response_text += f"Shape ID: {best_match.shape_id}\n"
        response_text += f"Shape Name: {best_match.name}\n"
        response_text += f"Confidence Score: {best_score:.2%}\n"
        response_text += f"Text Content: {best_match.text[:100]}{'...' if len(best_match.text) > 100 else ''}\n"

        return {
            "content": [{
                "type": "text",
                "text": response_text
            }]
        }
    except Exception as e:
        return {
            "content": [{
                "type": "text",
                "text": f"Error: {str(e)}"
            }],
            "is_error": True
        }

@tool("edit_shape", "Edit the text of a powerpoint element by shape id and find the data to edit it with. Research query is like: 'summarize the paper to get a description of the introduction'", {"shape_id": int, "research_query": str})
async def edit_shape(args: dict[str, Any]) -> dict[str, Any]:
    pptx_path = "poster_new.pptx" if os.path.exists("poster_new.pptx") else "poster.pptx"
    prs = Presentation(pptx_path)
    shapes = prs.slides[0].shapes

    previous_text = None
    for shape in shapes:
        if shape.shape_id == args["shape_id"]:
            previous_text = shape.text
            break

    length_of_previous_text = len(previous_text) if previous_text else 0
    with open("research_document.md", "r") as f:
        research_document = f.read()


    openai_api_key = os.getenv("OPENAI_API_KEY")
    client = OpenAI(api_key=openai_api_key)

    response = client.responses.create(
    model="gpt-4.1",
    input=f"Extract the data to edit the shape {args['shape_id']} with. You must use the research data here: {research_document} to answer a research task to get what it should say. The length of the previous text is {length_of_previous_text} characters. The new text should be a similar length to the previous text, ideally 80% of the previous text length. The research query is {args['research_query']}."
    )
    new_text = response.output_text

    for shape in shapes:
        print("HII", shape.shape_id)
        if shape.shape_id == args["shape_id"]:
            shape.text_frame.text = new_text
            new_path = "poster_new.pptx"
            prs.save(new_path)

            return { "content": [{ "type": "text", "text": f"Shape {args['shape_id']} text edited to: {new_text}" }] }
        
    return { "content": [{ "type": "text", "text": f"Shape {args['shape_id']} not found" }] }

@tool("prompt_edit", "Wait for human input to continue editing an element", {"shape_id": int, "proposed_update": str})
async def prompt_edit(args: dict[str, Any]) -> dict[str, Any]:
    pptx_path = "poster.pptx"
    prs = Presentation(pptx_path)
    shapes = prs.slides[0].shapes

    for shape in shapes:
        print("HII", shape.shape_id)
        if shape.shape_id == args["shape_id"]:
            print(f"Modifying shape {args['shape_id']} with text {args['proposed_update']}")
            input("Press Enter to continue...")
            return { "content": [{ "type": "text", "text": "Human input received, please continue to use edit_shape tool...." }] }
        
    return { "content": [{ "type": "text", "text": f"Shape {args['shape_id']} not found" }] }

async def main():

    # Basic usage
    # convert(
    #     ConversionConfig(
    #         pptx_path=Path('poster.pptx'),
    #         output_path=Path('slide_as_md.md'),
    #         image_dir=Path('img'),
    #         disable_notes=True
    #     )
    # )
    unzip_pptx("poster.pptx", "poster_extracted")
    # Create SDK MCP server with custom tools
    my_server = create_sdk_mcp_server(
        name="utilities",
        version="1.0.0",
        tools=[find_shape_id, edit_shape]
    )

    # Configure options with the server
    options = ClaudeAgentOptions(
        mcp_servers={"utils": my_server},
        allowed_tools=[
            "mcp__utils__find_shape_id",
            "mcp__utils__edit_shape"
        ],
    #     agents={
    #   'powerpoint-editor': AgentDefinition( description=f"Give this subagent a task to update the text for a subsection, as well as the description of a substring or keyword to search for the existing element with that substring, and then it will update it", prompt=f"You are a powerpoint editor with expertise in powerpoint slides. You must use the following research document to guide your new edits. {research_document}. Think about how to best generate new text that is based on this research document, which accomplishes the goal of the section. You must use the find_shape_id tool to find the shape id of the text in the introduction section. Then use the edit_shape tool to replace the description text with an appropriate length string that answers the question in the section.", tools=["find_shape_id", "edit_shape"], model="sonnet")
    #     }
    )


    plan_poster = """
    The fields you need to replace to make a new poster are below. Note, NEVER replace the actual section heading text, like the text "Introduction", instead you should replace the text that i describe under each section

    - [ ] Title Section:
    Title (starts with Academic Help..., goal is to describe/summarize research)
    Author (Starts with Sara Memmott..., goal is to list the author of the research)
    - [ ] Introduction Section
    Description (says Description of the introduction..., goal is to describe the research problem and purpose)
      - [ ] Research Questions Subsection
      Research Questions (numbered list of research questions, goal is to list the research questions)
    - [ ] Background Section
    Background (says Background research here, goal is to describe the background of the research)
    - [ ] Methods Section
      - [ ] Participants Subsection
      Participants (says Participants..., goal is to list the participants of the research)
      - [ ] Instrument Subsection
      Instrument (says Instrument..., goal is to describe the instrument of the research)
      - [ ] Administration Subsection
      Administration (says Administration..., goal is to describe the administration of the research)
    - [ ] Results Section
      Results (says Results here, goal is to describe the results of the research)
      Table (says Academic & Research Help Seeking Scales)
      Figure (says Preference for research help)
      - [ ] Research Question 1 Subsection
      Research Question 1 (bullet list says Having an adaptive ...)
      Figure (says Correlations between help seeking and research help sources)
      - [ ] Research Question 2 Subsection
      Research Question 2 (says among undergrad students, being in the 18-23 agree group predicted...)
      Figure (says Use of library help by age group, all students.)
      - [ ] Research Question 3 Subsection
      Research Question 3 (says No significant differences were found in preferred sources of research help by course, course level, or attendance at a class session conducted by a librarian.)
    - [ ] Discussion Section
      - [ ] Conclusions Subsection
      Conclusions (says Social work students ...)
      - [ ] Recommendations Subsection
      Recommendations (says Discuss the value of adaptive help seeking with students, in particular younger undergraduate students.)
    - [ ] References Section
    References (says Alexitch, L. R.)
    """

    # Use ClaudeSDKClient for interactive tool usage
    async with ClaudeSDKClient(options=options) as client:
        await client.query(f"First, read the entire powerpoint slides file by reading the files in the poster_extracted directory, namely the slide1.xml file. Then, here are the instructions to replace the data on the slide: {plan_poster}. Use this to guide the fields to replace using your tools. Then for each one field that must be replaced, do the following: You must use the find_shape_id tool to find the shape id of the text in the introduction section. Then use the edit_shape tool, WHICH passes in a research query of what this section should say, story/mission wise, to replace the description text with an appropriate length string that answers the question in the section. Keep track of your progress of filled out fields with TodoList. Skip charts for now",)

        # Process calculation response
        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        print(f"{block.text}")


asyncio.run(main())
