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
                l3_content = []

                # Try all possible normalized versions
                for key, contents in content_by_l3.items():
                    if (normalize_match(key[0], l1_name) and
                        normalize_match(key[1], l2_name) and
                        normalize_match(key[2], l3_name)):
                        l3_content.extend(contents)

                # Only create L3 Schema if it has content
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

            # Always create L2 group (even if empty) since it's a header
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

        # Always create L1 group (even if empty) since it's a header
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
