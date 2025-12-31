#!/usr/bin/env python3
"""
List available Gemini models and show commands to use them.

This script queries the Gemini API to find all models available to your API key
and displays them with usage commands.
"""

import os
import sys
import google.generativeai as genai
from typing import List, Dict

def setup_api():
    """Setup Gemini API using environment variable"""
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ ERROR: GEMINI_API_KEY environment variable not set!")
        print("\nTo set it, run:")
        print("  export GEMINI_API_KEY='your_api_key_here'")
        sys.exit(1)
    
    genai.configure(api_key=api_key)
    return api_key

def list_available_models() -> List[Dict]:
    """List all available models from Gemini API"""
    try:
        models = genai.list_models()
        available_models = []
        
        for model in models:
            # Filter for models that support generateContent
            if 'generateContent' in model.supported_generation_methods:
                model_info = {
                    'name': model.name.replace('models/', ''),
                    'display_name': model.display_name,
                    'description': model.description,
                    'supported_methods': model.supported_generation_methods,
                    'input_token_limit': getattr(model, 'input_token_limit', 'N/A'),
                    'output_token_limit': getattr(model, 'output_token_limit', 'N/A'),
                }
                available_models.append(model_info)
        
        return available_models
    except Exception as e:
        print(f"❌ Error listing models: {e}")
        sys.exit(1)

def categorize_model(model_name: str) -> str:
    """Categorize model by series"""
    if 'gemini-2.5' in model_name or 'gemini-2.0' in model_name:
        return "Gemini 2.x (Latest)"
    elif 'gemini-1.5' in model_name:
        return "Gemini 1.5 (Stable)"
    elif 'gemini-1.0' in model_name:
        return "Gemini 1.0 (Legacy)"
    else:
        return "Other"

def format_token_limit(limit):
    """Format token limit for display"""
    if limit == 'N/A' or limit is None:
        return 'N/A'
    if limit >= 1000000:
        return f"{limit/1000000:.1f}M"
    elif limit >= 1000:
        return f"{limit/1000:.1f}K"
    return str(limit)

def print_model_info(models: List[Dict]):
    """Print formatted model information"""
    if not models:
        print("❌ No models found that support generateContent")
        return
    
    print("\n" + "="*80)
    print("🤖 AVAILABLE GEMINI MODELS")
    print("="*80)
    print(f"\nFound {len(models)} model(s) available to your API key\n")
    
    # Group by category
    categories = {}
    for model in models:
        category = categorize_model(model['name'])
        if category not in categories:
            categories[category] = []
        categories[category].append(model)
    
    # Print by category
    for category in sorted(categories.keys()):
        print(f"\n📦 {category}")
        print("-" * 80)
        
        for model in categories[category]:
            print(f"\n  Model Name: {model['name']}")
            if model['display_name']:
                print(f"  Display Name: {model['display_name']}")
            if model['description']:
                print(f"  Description: {model['description']}")
            print(f"  Input Tokens: {format_token_limit(model['input_token_limit'])}")
            print(f"  Output Tokens: {format_token_limit(model['output_token_limit'])}")
            
            # Usage command
            print(f"\n  💻 Usage Command:")
            print(f"     python generate_proposals.py --model {model['name']} --delay 5.0")
            
            # Python code example
            print(f"\n  📝 Python Code:")
            print(f"     import google.generativeai as genai")
            print(f"     genai.configure(api_key=os.getenv('GEMINI_API_KEY'))")
            print(f"     model = genai.GenerativeModel('{model['name']}')")
            print(f"     response = model.generate_content('Your prompt here')")
            
            print()

def print_summary(models: List[Dict]):
    """Print quick summary of models"""
    print("\n" + "="*80)
    print("📋 QUICK REFERENCE")
    print("="*80)
    print("\nAvailable model names (for --model flag):\n")
    
    for model in models:
        category = categorize_model(model['name'])
        marker = "⭐" if "flash" in model['name'].lower() else "  "
        print(f"  {marker} {model['name']:<35} ({category})")
    
    print("\n" + "="*80)
    print("💡 RECOMMENDATIONS")
    print("="*80)
    
    # Find recommended models
    flash_models = [m for m in models if 'flash' in m['name'].lower()]
    pro_models = [m for m in models if 'pro' in m['name'].lower() and 'flash' not in m['name'].lower()]
    
    if flash_models:
        print("\n🚀 For Speed (Recommended for free tier):")
        for model in flash_models[:2]:  # Show first 2 flash models
            print(f"   python generate_proposals.py --model {model['name']} --delay 5.0")
    
    if pro_models:
        print("\n🎯 For Quality:")
        for model in pro_models[:1]:  # Show first pro model
            print(f"   python generate_proposals.py --model {model['name']} --delay 5.0")
    
    print("\n⚠️  Rate Limits:")
    print("   - Gemini 1.5: ~15 requests/minute → use --delay 5.0 minimum")
    print("   - Gemini 2.0/2.5: ~2 requests/minute → use --delay 35.0 minimum")
    print()

def main():
    """Main function"""
    print("🔍 Checking Gemini API for available models...")
    print("   (Using GEMINI_API_KEY from environment)")
    
    # Setup API
    api_key = setup_api()
    print(f"✅ API key found (starts with: {api_key[:10]}...)")
    
    # List models
    print("\n📡 Querying Gemini API...")
    models = list_available_models()
    
    # Print information
    print_model_info(models)
    print_summary(models)
    
    print("✅ Done!")

if __name__ == "__main__":
    main()
