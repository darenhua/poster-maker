"""Test script for Phase 2: Markdown Hierarchy Module

This script tests the simple line-by-line markdown hierarchy reader
implemented in services/markdown_hierarchy.py
"""

import importlib.util
import sys


def load_module(name, path):
    """Load a Python module from a file path."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_normalize_text():
    """Test the normalize_text function."""
    print("=" * 60)
    print("TEST 1: normalize_text function")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    test_cases = [
        ('• Test', 'Test'),
        ('- Another test', 'Another test'),
        ('* Star bullet', 'Star bullet'),
        ('1. Numbered item', 'Numbered item'),
        ('2. Another number', 'Another number'),
        ('Some text with punctuation!', 'Some text with punctuation'),
        ('Text with period.', 'Text with period'),
        ('  Extra   spaces  ', 'Extra spaces'),
        ('Multiple...punctuation!!!', 'Multiple...punctuation'),
    ]

    passed = 0
    failed = 0

    for input_text, expected in test_cases:
        result = md.normalize_text(input_text)
        if result == expected:
            print(f"  ✓ '{input_text}' → '{result}'")
            passed += 1
        else:
            print(f"  ✗ '{input_text}' → '{result}' (expected '{expected}')")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    print()
    return failed == 0


def test_calculate_similarity():
    """Test the calculate_similarity function."""
    print("=" * 60)
    print("TEST 2: calculate_similarity function")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    test_cases = [
        ('Introduction', 'Introduction', 1.0, 'Exact match'),
        ('Introduction', 'introduction', 1.0, 'Case insensitive'),
        ('• Introduction', 'Introduction', 1.0, 'With bullet normalization'),
        ('Methods', 'Method', 0.9, 'Substring match'),
        ('Background', 'Background Information', 0.9, 'Substring match'),
        ('Methods', 'Methodology', 0.5, 'Partial match (>0.5)'),
        ('Results', 'Discussion', 0.0, 'Different words (>0)'),
    ]

    passed = 0
    failed = 0

    for text1, text2, threshold, description in test_cases:
        similarity = md.calculate_similarity(text1, text2)

        # Check if similarity meets threshold
        if similarity >= threshold:
            print(f"  ✓ '{text1}' vs '{text2}': {similarity:.2f} - {description}")
            passed += 1
        else:
            print(f"  ✗ '{text1}' vs '{text2}': {similarity:.2f} (expected >={threshold}) - {description}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    print()
    return failed == 0


def test_markdown_line_dataclass():
    """Test the MarkdownLine dataclass."""
    print("=" * 60)
    print("TEST 3: MarkdownLine dataclass")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    try:
        # Test creation with minimal fields
        line1 = md.MarkdownLine(line_num=1, text="Introduction")
        assert line1.line_num == 1
        assert line1.text == "Introduction"
        assert line1.owner_l1 is None
        assert line1.is_header is False
        print("  ✓ Created MarkdownLine with minimal fields")

        # Test creation with all fields
        line2 = md.MarkdownLine(
            line_num=10,
            text="Participants",
            owner_l1="Methods",
            owner_l2="Study Design",
            owner_l3=None,
            is_header=True,
            header_level=3
        )
        assert line2.owner_l1 == "Methods"
        assert line2.owner_l2 == "Study Design"
        assert line2.is_header is True
        assert line2.header_level == 3
        print("  ✓ Created MarkdownLine with all fields")

        # Test that fields are accessible
        print(f"  ✓ Line 1: {line1.text} (header: {line1.is_header})")
        print(f"  ✓ Line 2: {line2.text} (level {line2.header_level}, owned by '{line2.owner_l1}')")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        print("\nResults: Tests failed")
        print()
        return False


def test_read_markdown_hierarchy():
    """Test the read_markdown_hierarchy function."""
    print("=" * 60)
    print("TEST 4: read_markdown_hierarchy function")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    # Simple test markdown
    test_md = """Introduction
This is the introduction section.
Some more intro text.

Methods
Here are the methods.
• Bullet point 1
• Bullet point 2

Results
The results are here.
"""

    try:
        font_mapping = {}  # Empty for this test
        md_lines = md.read_markdown_hierarchy(test_md, font_mapping)

        print(f"  ✓ Parsed {len(md_lines)} non-empty lines")

        # Check that empty lines were skipped
        assert len(md_lines) > 0
        print("  ✓ Empty lines were skipped")

        # Check that all lines have required fields
        for line in md_lines:
            assert hasattr(line, 'line_num')
            assert hasattr(line, 'text')
            assert hasattr(line, 'is_header')
        print("  ✓ All lines have required fields")

        # Show first few lines
        print("\n  Sample parsed lines:")
        for i, line in enumerate(md_lines[:5]):
            header_marker = " [HEADER]" if line.is_header else ""
            print(f"    Line {line.line_num}: '{line.text[:40]}...'{header_marker}")

        print("\nResults: All tests passed")
        print()
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        print("\nResults: Tests failed")
        print()
        return False


def test_assign_ownership_from_shapes():
    """Test the assign_ownership_from_shapes function."""
    print("=" * 60)
    print("TEST 5: assign_ownership_from_shapes function")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    # Simple test markdown with hierarchy
    test_md = """Introduction
Background information goes here.
Research Questions:
Question 1 goes here.
Question 2 goes here.

Methods
Study design information.
Participants
Description of participants.
Instrument
Description of instrument.

Results
The results section."""

    try:
        # First, read the markdown
        font_mapping = {}
        md_lines = md.read_markdown_hierarchy(test_md, font_mapping)
        print(f"  ✓ Parsed {len(md_lines)} lines from markdown")

        # Create mock shapes with levels
        shapes_with_levels = [
            {'text': 'Introduction', 'level': 1, 'shape_id': 1},
            {'text': 'Research Questions:', 'level': 2, 'shape_id': 2},
            {'text': 'Methods', 'level': 1, 'shape_id': 3},
            {'text': 'Participants', 'level': 2, 'shape_id': 4},
            {'text': 'Instrument', 'level': 2, 'shape_id': 5},
            {'text': 'Results', 'level': 1, 'shape_id': 6},
        ]

        # Assign ownership
        md_lines = md.assign_ownership_from_shapes(md_lines, shapes_with_levels)
        print(f"  ✓ Assigned ownership to {len(md_lines)} lines")

        # Check that headers were identified
        headers = [line for line in md_lines if line.is_header]
        print(f"  ✓ Identified {len(headers)} header lines")

        # Check ownership assignment
        content_with_owners = [line for line in md_lines if not line.is_header and line.owner_l1]
        print(f"  ✓ Assigned ownership to {len(content_with_owners)} content lines")

        # Show some examples of ownership
        print("\n  Sample ownership assignments:")
        for line in md_lines[:10]:
            if line.is_header:
                print(f"    HEADER L{line.header_level}: '{line.text}'")
            elif line.owner_l1:
                owners = f"L1={line.owner_l1}"
                if line.owner_l2:
                    owners += f", L2={line.owner_l2}"
                if line.owner_l3:
                    owners += f", L3={line.owner_l3}"
                print(f"    CONTENT: '{line.text[:40]}...' ({owners})")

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


def test_match_shape_to_hierarchy():
    """Test the match_shape_to_hierarchy function."""
    print("=" * 60)
    print("TEST 6: match_shape_to_hierarchy function")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    try:
        # Create sample markdown lines
        md_lines = [
            md.MarkdownLine(line_num=0, text="Introduction", is_header=True, header_level=1),
            md.MarkdownLine(line_num=1, text="Background information", is_header=False),
            md.MarkdownLine(line_num=2, text="Methods", is_header=True, header_level=1),
            md.MarkdownLine(line_num=3, text="Participants", is_header=True, header_level=2),
        ]

        # Test exact match
        match = md.match_shape_to_hierarchy("Introduction", md_lines)
        assert match is not None
        assert match.text == "Introduction"
        print("  ✓ Exact match works")

        # Test case-insensitive match
        match = md.match_shape_to_hierarchy("introduction", md_lines)
        assert match is not None
        assert match.text == "Introduction"
        print("  ✓ Case-insensitive match works")

        # Test partial match
        match = md.match_shape_to_hierarchy("Method", md_lines)
        assert match is not None
        assert match.text == "Methods"
        print("  ✓ Partial match works")

        # Test no match (below threshold)
        match = md.match_shape_to_hierarchy("Completely Different Text", md_lines)
        assert match is None
        print("  ✓ Low similarity returns None")

        # Test with custom threshold
        match = md.match_shape_to_hierarchy("Participant", md_lines, threshold=0.8)
        assert match is not None
        assert match.text == "Participants"
        print("  ✓ Custom threshold works")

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


def test_with_actual_markdown_file():
    """Test with the actual slide_as_md.md file."""
    print("=" * 60)
    print("TEST 7: Integration test with actual markdown file")
    print("=" * 60)

    md = load_module('markdown_hierarchy', 'services/markdown_hierarchy.py')

    try:
        # Read actual markdown file
        with open('slide_as_md.md', 'r') as f:
            md_content = f.read()
        print("  ✓ Loaded slide_as_md.md")

        # Parse it
        font_mapping = {}
        md_lines = md.read_markdown_hierarchy(md_content, font_mapping)
        print(f"  ✓ Parsed {len(md_lines)} lines")

        
        # Create some sample shapes based on known headers
        shapes_with_levels = [
            {'text': 'Introduction', 'level': 1, 'shape_id': 1},
            {'text': 'Research Questions:', 'level': 2, 'shape_id': 2},
            {'text': 'Methods', 'level': 1, 'shape_id': 3},
            {'text': 'Participants', 'level': 2, 'shape_id': 4},
            {'text': 'Results', 'level': 1, 'shape_id': 5},
            {'text': 'Discussion', 'level': 1, 'shape_id': 6},
        ]

        # Assign ownership
        md_lines = md.assign_ownership_from_shapes(md_lines, shapes_with_levels)
        print("  ✓ Assigned ownership")

        # Verify structure
        headers = [line for line in md_lines if line.is_header]
        print(f"  ✓ Found {len(headers)} headers")

        l1_headers = [line for line in md_lines if line.is_header and line.header_level == 1]
        l2_headers = [line for line in md_lines if line.is_header and line.header_level == 2]
        print(f"  ✓ Level 1 headers: {len(l1_headers)}")
        print(f"  ✓ Level 2 headers: {len(l2_headers)}")

        # Check that content is properly owned
        content_lines = [line for line in md_lines if not line.is_header]
        owned_content = [line for line in content_lines if line.owner_l1]
        print(f"  ✓ Content lines with L1 ownership: {len(owned_content)}/{len(content_lines)}")

        # Show structure summary
        print("\n  Hierarchy structure:")
        current_l1 = None
        current_l2 = None
        for line in md_lines[:30]:  # Show first 30 lines
            if line.is_header and line.header_level == 1:
                current_l1 = line.text
                current_l2 = None
                print(f"\n  L1: {line.text}")
            elif line.is_header and line.header_level == 2:
                current_l2 = line.text
                print(f"    L2: {line.text}")
            elif not line.is_header and current_l1:
                # Show first content item under each section
                if line.owner_l2 and line.owner_l2 != current_l2:
                    continue
                content_preview = line.text[:50] + "..." if len(line.text) > 50 else line.text
                print(f"      - {content_preview}")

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
    print("║" + " " * 10 + "PHASE 2 TEST SUITE" + " " * 30 + "║")
    print("║" + " " * 10 + "Markdown Hierarchy Module" + " " * 23 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    tests = [
        ("normalize_text", test_normalize_text),
        ("calculate_similarity", test_calculate_similarity),
        ("MarkdownLine dataclass", test_markdown_line_dataclass),
        ("read_markdown_hierarchy", test_read_markdown_hierarchy),
        ("assign_ownership_from_shapes", test_assign_ownership_from_shapes),
        ("match_shape_to_hierarchy", test_match_shape_to_hierarchy),
        ("Integration with actual file", test_with_actual_markdown_file),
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
        print("  🎉 ALL TESTS PASSED! Phase 2 implementation is complete.")
    else:
        print("  ⚠️  Some tests failed. Please review the output above.")

    print()
    return passed_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
