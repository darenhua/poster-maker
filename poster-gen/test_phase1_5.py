"""Test script for Phase 1.5 - Font-Based Category Analysis"""

import os
from main import import_powerpoint
from services.font_analyzer import extract_font_categories
from services.llm_interface import LLMInterface

def test_font_categorization():
    """Test the complete Phase 1.5 workflow"""
    
    print("=" * 60)
    print("Phase 1.5: Font-Based Category Analysis Test")
    print("=" * 60)
    
    # Step 1: Import PowerPoint shapes
    print("\n[1] Importing PowerPoint shapes...")
    shapes = import_powerpoint("poster.pptx")
    print(f"   Imported {len(shapes)} shapes")
    print(shapes)
    # Filter to text shapes
    text_shapes = [s for s in shapes if s.shape_type.startswith('TEXT_BOX') or s.shape_type.startswith('PLACEHOLDER')]
    print(f"   Found {len(text_shapes)} text shapes")
    
    # Step 2: Extract font categories
    print("\n[2] Extracting font categories...")
    shapes_data = [
        {
            'shape_id': s.shape_id,
            'name': s.name,
            'font_size': s.font_size,
            'bold': s.bold,
            'text': s.text,
        }
        for s in text_shapes
    ]
    font_categories = extract_font_categories(shapes_data)
    print(f"   Found {len(font_categories)} unique font categories:")
    for cat in font_categories:
        print(f"   - Size: {cat.font_size}pt, Bold: {cat.is_bold}, Count: {cat.count}")
        
        for text in cat.sample_texts:
            print(f"     Sample: {text['text']}")
    
    # Step 3: Initialize LLM interface (with or without API key)
    print("\n[3] Initializing LLM interface...")
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("   WARNING: No OPENAI_API_KEY found - will use fallback heuristics")
        print("   Set OPENAI_API_KEY environment variable to test LLM categorization")
        return
    
    try:
        llm = LLMInterface(api_key=api_key)
        print("   ✓ LLM interface initialized")
    except Exception as e:
        print(f"   ERROR: Failed to initialize LLM: {e}")
        return
    
    # Step 4: Categorize font styles using LLM
    print("\n[4] Categorizing font styles with LLM...")
    font_mapping = llm.categorize_font_styles(font_categories)
    print("font_mapping===========")
    print(font_mapping)
    

if __name__ == "__main__":
    test_font_categorization()

