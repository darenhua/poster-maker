"""Validation service for schema tree correctness."""

from dataclasses import dataclass
from typing import List
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import Schema, Fillable, Shape


@dataclass
class ValidationResult:
    """Result of schema tree validation."""
    is_valid: bool
    errors: List[str]
    stats: dict


def validate_schema_tree(schema: Schema, original_shapes: List[Shape]) -> ValidationResult:
    """
    Validate that the schema tree is properly formed and covers all shapes.

    Args:
        schema: The root schema to validate
        original_shapes: Original list of all shapes from PowerPoint

    Returns:
        ValidationResult with errors and statistics
    """
    errors = []

    # Collect all shapes in the tree
    shapes_in_tree = []

    def collect_shapes(node):
        if isinstance(node, Fillable):
            shapes_in_tree.append(node.shape)
        elif isinstance(node, Schema):
            for child in node.groups:
                collect_shapes(child)

    collect_shapes(schema)

    # Count text shapes that should be in tree
    text_shapes = [s for s in original_shapes if s.shape_type.startswith('TEXT_BOX') or s.shape_type.startswith('PLACEHOLDER')]

    # Check coverage
    shape_ids_in_tree = {s.shape_id for s in shapes_in_tree}
    text_shape_ids = {s.shape_id for s in text_shapes}

    missing_shapes = text_shape_ids - shape_ids_in_tree
    if missing_shapes:
        errors.append(f"Missing {len(missing_shapes)} shapes in tree: {missing_shapes}")

    # Calculate statistics
    stats = {
        "total_shapes_in_tree": len(shapes_in_tree),
        "total_text_shapes": len(text_shapes),
        "coverage_percent": round(len(shapes_in_tree) / len(text_shapes) * 100, 2) if text_shapes else 0
    }

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        stats=stats
    )
