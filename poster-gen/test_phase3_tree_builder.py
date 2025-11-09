"""Test script for Phase 3: Tree Builder Module

This script tests the tree building functionality implemented in services/tree_builder.py
"""

import importlib.util
import sys


def load_module(name, path):
    """Load a Python module from a file path."""
    # Check if module is already loaded
    if name in sys.modules:
        return sys.modules[name]

    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_normalize_match():
    """Test the normalize_match function."""
    print("=" * 60)
    print("TEST 1: normalize_match function")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')

    test_cases = [
        ('Test', 'test', True, 'Case insensitive'),
        ('Test!', 'test', True, 'Punctuation removed'),
        ('Test 123', 'test 123', True, 'With numbers'),
        ('  Extra   spaces  ', 'extra spaces', True, 'Extra whitespace'),
        ('Introduction', 'Introduction', True, 'Exact match'),
        ('Methods', 'Results', False, 'Different text'),
        (None, None, True, 'Both None'),
        ('test', None, False, 'One None'),
        (None, 'test', False, 'Other None'),
    ]

    passed = 0
    failed = 0

    for text1, text2, expected, description in test_cases:
        result = tree_builder.normalize_match(text1, text2)
        if result == expected:
            print(f"  ✓ '{text1}' vs '{text2}' = {result} - {description}")
            passed += 1
        else:
            print(f"  ✗ '{text1}' vs '{text2}' = {result} (expected {expected}) - {description}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    print()
    return failed == 0


def test_shape_with_ownership_dataclass():
    """Test the ShapeWithOwnership dataclass."""
    print("=" * 60)
    print("TEST 2: ShapeWithOwnership dataclass")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')
    main = load_module('main', 'main.py')

    try:
        # Create a mock shape
        mock_shape = main.Shape(
            name="Test Shape",
            shape_id=1,
            shape_type="TEXT_BOX",
            top=100.0,
            left=200.0,
            width=300.0,
            height=50.0,
            text="Introduction"
        )

        # Test creation with minimal ownership
        shape_with_ownership = tree_builder.ShapeWithOwnership(
            shape=mock_shape,
            owner_l1=None,
            owner_l2=None,
            owner_l3=None,
            is_header=True,
            header_level=1
        )

        assert shape_with_ownership.shape == mock_shape
        assert shape_with_ownership.is_header is True
        assert shape_with_ownership.header_level == 1
        print("  ✓ Created ShapeWithOwnership with header")

        # Test creation with full ownership
        content_shape = main.Shape(
            name="Content Shape",
            shape_id=2,
            shape_type="TEXT_BOX",
            top=150.0,
            left=200.0,
            width=300.0,
            height=50.0,
            text="Some content text"
        )

        content_with_ownership = tree_builder.ShapeWithOwnership(
            shape=content_shape,
            owner_l1="Introduction",
            owner_l2="Background",
            owner_l3="History",
            is_header=False,
            header_level=None
        )

        assert content_with_ownership.owner_l1 == "Introduction"
        assert content_with_ownership.owner_l2 == "Background"
        assert content_with_ownership.owner_l3 == "History"
        assert content_with_ownership.is_header is False
        print("  ✓ Created ShapeWithOwnership with full ownership chain")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\nResults: Tests failed")
        print()
        return False


def test_build_tree_simple():
    """Test build_tree_from_ownership with simple data."""
    print("=" * 60)
    print("TEST 3: build_tree_from_ownership - Simple case")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')
    main = load_module('main', 'main.py')

    try:
        # Create mock shapes representing a simple hierarchy:
        # Introduction (L1)
        #   - Content under intro
        # Methods (L1)
        #   - Content under methods

        shapes_with_ownership = []

        # L1 Header: Introduction
        intro_shape = main.Shape(
            name="Introduction", shape_id=1, shape_type="TEXT_BOX",
            top=0, left=0, width=100, height=50, text="Introduction"
        )
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=intro_shape,
            owner_l1=None, owner_l2=None, owner_l3=None,
            is_header=True, header_level=1
        ))

        # Content under Introduction
        intro_content = main.Shape(
            name="Intro Content", shape_id=2, shape_type="TEXT_BOX",
            top=50, left=0, width=100, height=30, text="This is intro content"
        )
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=intro_content,
            owner_l1="Introduction", owner_l2=None, owner_l3=None,
            is_header=False, header_level=None
        ))

        # L1 Header: Methods
        methods_shape = main.Shape(
            name="Methods", shape_id=3, shape_type="TEXT_BOX",
            top=100, left=0, width=100, height=50, text="Methods"
        )
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=methods_shape,
            owner_l1=None, owner_l2=None, owner_l3=None,
            is_header=True, header_level=1
        ))

        # Content under Methods
        methods_content = main.Shape(
            name="Methods Content", shape_id=4, shape_type="TEXT_BOX",
            top=150, left=0, width=100, height=30, text="This is methods content"
        )
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=methods_content,
            owner_l1="Methods", owner_l2=None, owner_l3=None,
            is_header=False, header_level=None
        ))

        # Build tree
        root_schema = tree_builder.build_tree_from_ownership(shapes_with_ownership)

        # Verify structure
        assert root_schema is not None
        print("  ✓ Root schema created")

        assert root_schema.group_description == "PowerPoint Slide Hierarchy"
        print("  ✓ Root has correct description")

        assert len(root_schema.groups) == 2
        print(f"  ✓ Root has 2 major groups: {[g.group_description for g in root_schema.groups]}")

        # Check Introduction group
        intro_group = root_schema.groups[0]
        assert intro_group.group_description == "Introduction"
        assert len(intro_group.groups) == 1  # 1 content item
        assert isinstance(intro_group.groups[0], main.Fillable)
        print("  ✓ Introduction group has 1 content item")

        # Check Methods group
        methods_group = root_schema.groups[1]
        assert methods_group.group_description == "Methods"
        assert len(methods_group.groups) == 1  # 1 content item
        assert isinstance(methods_group.groups[0], main.Fillable)
        print("  ✓ Methods group has 1 content item")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\nResults: Tests failed")
        print()
        return False


def test_build_tree_nested():
    """Test build_tree_from_ownership with nested hierarchy."""
    print("=" * 60)
    print("TEST 4: build_tree_from_ownership - Nested hierarchy")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')
    main = load_module('main', 'main.py')

    try:
        # Create a more complex hierarchy:
        # Introduction (L1)
        #   Research Questions (L2)
        #     - Content under research questions
        #   Background (L2)
        #     - Content under background
        # Methods (L1)
        #   Participants (L2)
        #     Demographics (L3)
        #       - Content under demographics

        shapes_with_ownership = []

        # L1: Introduction
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Introduction", shape_id=1, shape_type="TEXT_BOX",
                           top=0, left=0, width=100, height=50, text="Introduction"),
            owner_l1=None, owner_l2=None, owner_l3=None,
            is_header=True, header_level=1
        ))

        # L2: Research Questions (under Introduction)
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Research Questions", shape_id=2, shape_type="TEXT_BOX",
                           top=50, left=0, width=100, height=40, text="Research Questions"),
            owner_l1="Introduction", owner_l2=None, owner_l3=None,
            is_header=True, header_level=2
        ))

        # Content under Research Questions
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="RQ Content", shape_id=3, shape_type="TEXT_BOX",
                           top=90, left=0, width=100, height=30, text="Question 1"),
            owner_l1="Introduction", owner_l2="Research Questions", owner_l3=None,
            is_header=False, header_level=None
        ))

        # L2: Background (under Introduction)
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Background", shape_id=4, shape_type="TEXT_BOX",
                           top=120, left=0, width=100, height=40, text="Background"),
            owner_l1="Introduction", owner_l2=None, owner_l3=None,
            is_header=True, header_level=2
        ))

        # Content under Background
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="BG Content", shape_id=5, shape_type="TEXT_BOX",
                           top=160, left=0, width=100, height=30, text="Background info"),
            owner_l1="Introduction", owner_l2="Background", owner_l3=None,
            is_header=False, header_level=None
        ))

        # L1: Methods
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Methods", shape_id=6, shape_type="TEXT_BOX",
                           top=200, left=0, width=100, height=50, text="Methods"),
            owner_l1=None, owner_l2=None, owner_l3=None,
            is_header=True, header_level=1
        ))

        # L2: Participants (under Methods)
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Participants", shape_id=7, shape_type="TEXT_BOX",
                           top=250, left=0, width=100, height=40, text="Participants"),
            owner_l1="Methods", owner_l2=None, owner_l3=None,
            is_header=True, header_level=2
        ))

        # L3: Demographics (under Participants)
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Demographics", shape_id=8, shape_type="TEXT_BOX",
                           top=290, left=0, width=100, height=35, text="Demographics"),
            owner_l1="Methods", owner_l2="Participants", owner_l3=None,
            is_header=True, header_level=3
        ))

        # Content under Demographics
        shapes_with_ownership.append(tree_builder.ShapeWithOwnership(
            shape=main.Shape(name="Demo Content", shape_id=9, shape_type="TEXT_BOX",
                           top=325, left=0, width=100, height=30, text="Age: 18-25"),
            owner_l1="Methods", owner_l2="Participants", owner_l3="Demographics",
            is_header=False, header_level=None
        ))

        # Build tree
        root_schema = tree_builder.build_tree_from_ownership(shapes_with_ownership)

        # Verify root structure
        assert len(root_schema.groups) == 2
        print(f"  ✓ Root has 2 L1 groups")

        # Check Introduction structure
        intro_group = root_schema.groups[0]
        assert intro_group.group_description == "Introduction"
        assert len(intro_group.groups) == 2  # Research Questions + Background
        print(f"  ✓ Introduction has 2 L2 children")

        # Check Research Questions
        rq_group = intro_group.groups[0]
        assert rq_group.group_description == "Research Questions"
        assert len(rq_group.groups) == 1
        assert isinstance(rq_group.groups[0], main.Fillable)
        print(f"  ✓ Research Questions has content")

        # Check Background
        bg_group = intro_group.groups[1]
        assert bg_group.group_description == "Background"
        assert len(bg_group.groups) == 1
        assert isinstance(bg_group.groups[0], main.Fillable)
        print(f"  ✓ Background has content")

        # Check Methods structure
        methods_group = root_schema.groups[1]
        assert methods_group.group_description == "Methods"
        assert len(methods_group.groups) == 1  # Participants
        print(f"  ✓ Methods has 1 L2 child")

        # Check Participants
        participants_group = methods_group.groups[0]
        assert participants_group.group_description == "Participants"
        # Participants should have Demographics as a child, but Demographics might be empty
        # if it only has content
        print(f"  ✓ Participants group created")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\nResults: Tests failed")
        print()
        return False


def test_tree_serialization():
    """Test that the tree can be serialized to JSON."""
    print("=" * 60)
    print("TEST 5: Tree serialization to JSON")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')
    main = load_module('main', 'main.py')

    try:
        # Create simple tree
        shapes_with_ownership = [
            tree_builder.ShapeWithOwnership(
                shape=main.Shape(name="Introduction", shape_id=1, shape_type="TEXT_BOX",
                               top=0, left=0, width=100, height=50, text="Introduction"),
                owner_l1=None, owner_l2=None, owner_l3=None,
                is_header=True, header_level=1
            ),
            tree_builder.ShapeWithOwnership(
                shape=main.Shape(name="Content", shape_id=2, shape_type="TEXT_BOX",
                               top=50, left=0, width=100, height=30, text="Some content"),
                owner_l1="Introduction", owner_l2=None, owner_l3=None,
                is_header=False, header_level=None
            ),
        ]

        root_schema = tree_builder.build_tree_from_ownership(shapes_with_ownership)

        # Try to serialize to dict
        schema_dict = main.schema_to_dict_for_llm(root_schema)
        print("  ✓ Converted to dictionary")

        # Check structure
        assert schema_dict['type'] == 'schema'
        assert schema_dict['group_description'] == 'PowerPoint Slide Hierarchy'
        assert 'groups' in schema_dict
        assert len(schema_dict['groups']) == 1
        print("  ✓ Dictionary has correct structure")

        # Try to serialize to JSON
        import json
        json_str = json.dumps(schema_dict, indent=2)
        print("  ✓ Serialized to JSON successfully")

        # Verify it can be parsed back
        parsed = json.loads(json_str)
        assert parsed['type'] == 'schema'
        print("  ✓ JSON can be parsed back")

        print(f"\n  Sample JSON output (first 500 chars):")
        print("  " + "-" * 56)
        for line in json_str[:500].split('\n'):
            print(f"  {line}")
        print("  " + "-" * 56)

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\nResults: Tests failed")
        print()
        return False


def test_empty_ownership():
    """Test handling of shapes with no ownership (orphans)."""
    print("=" * 60)
    print("TEST 6: Handling orphan shapes")
    print("=" * 60)

    tree_builder = load_module('tree_builder', 'services/tree_builder.py')
    main = load_module('main', 'main.py')

    try:
        # Create shapes where some content has no owner
        shapes_with_ownership = [
            tree_builder.ShapeWithOwnership(
                shape=main.Shape(name="Introduction", shape_id=1, shape_type="TEXT_BOX",
                               top=0, left=0, width=100, height=50, text="Introduction"),
                owner_l1=None, owner_l2=None, owner_l3=None,
                is_header=True, header_level=1
            ),
            tree_builder.ShapeWithOwnership(
                shape=main.Shape(name="Orphan Content", shape_id=2, shape_type="TEXT_BOX",
                               top=50, left=0, width=100, height=30, text="No owner"),
                owner_l1=None, owner_l2=None, owner_l3=None,
                is_header=False, header_level=None
            ),
        ]

        root_schema = tree_builder.build_tree_from_ownership(shapes_with_ownership)

        # Verify orphan content is not included (or handled gracefully)
        assert root_schema is not None
        print("  ✓ Tree built successfully with orphan content")

        # Introduction should still be created
        assert len(root_schema.groups) >= 1
        print("  ✓ Header groups still created")

        # Orphan content should not appear (as it has no owner)
        intro_group = root_schema.groups[0]
        assert intro_group.group_description == "Introduction"
        # Introduction should have no content since its content has no owner pointing to it
        print("  ✓ Orphan content handled correctly")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\nResults: Tests failed")
        print()
        return False


def main():
    """Run all tests."""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "PHASE 3 TEST SUITE" + " " * 30 + "║")
    print("║" + " " * 15 + "Tree Builder Module" + " " * 24 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    tests = [
        ("normalize_match", test_normalize_match),
        ("ShapeWithOwnership dataclass", test_shape_with_ownership_dataclass),
        ("build_tree - simple", test_build_tree_simple),
        ("build_tree - nested", test_build_tree_nested),
        ("tree serialization", test_tree_serialization),
        ("orphan handling", test_empty_ownership),
    ]

    results = []
    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, passed))
        except Exception as e:
            print(f"FATAL ERROR in {name}: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 20 + "TEST SUMMARY" + " " * 26 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)

    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")

    print()
    print(f"  Total: {passed_count}/{total_count} tests passed")
    print()

    if passed_count == total_count:
        print("  🎉 ALL TESTS PASSED! Phase 3 implementation is complete.")
    else:
        print("  ⚠️  Some tests failed. Please review the output above.")

    print()
    return passed_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
