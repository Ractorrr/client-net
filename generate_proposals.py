import json
import os
import time
import google.generativeai as genai
from typing import Dict, List
import logging
import re
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('proposal_generation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configure Gemini API
def setup_gemini(model_name='gemini-1.5-flash'):
    """
    Setup Gemini API with API key from environment variable
    
    Available models:
    
    Gemini 1.5 Series (Stable, Good for Free Tier):
    - gemini-1.5-flash (fastest, cheapest, 15 RPM free tier)
    - gemini-1.5-flash-8b (very fast, very cheap)
    - gemini-1.5-pro (more powerful, better quality)
    
    Gemini 2.0 Series (Experimental, Stricter Limits):
    - gemini-2.0-flash-exp (2 RPM free tier - VERY LIMITED!)
    
    If using experimental models, use VERY SLOW delays (--delay 30.0 or more)!
    """
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable not set")
    genai.configure(api_key=api_key)
    logger.info(f"Using model: {model_name}")
    
    # Warn about experimental models
    if 'exp' in model_name or '2.0' in model_name or '2.5' in model_name:
        logger.warning("⚠️  You're using an experimental model with VERY strict rate limits!")
        logger.warning("⚠️  Free tier typically allows only 2 requests per minute")
        logger.warning("⚠️  Recommended: Use --delay 30.0 or higher")
        logger.warning("⚠️  Or switch to gemini-1.5-flash with --model gemini-1.5-flash")
    
    return genai.GenerativeModel(model_name)

def load_system_prompt(prompt_file: str = None) -> str:
    """
    Load system prompt from file or use default
    
    Args:
        prompt_file: Path to prompt file (optional)
    
    Returns:
        System prompt text
    """
    if prompt_file and os.path.exists(prompt_file):
        logger.info(f"Loading system prompt from: {prompt_file}")
        with open(prompt_file, 'r', encoding='utf-8') as f:
            return f.read().strip()
    else:
        logger.info("Using default system prompt")
        return DEFAULT_SYSTEM_PROMPT

# Default system prompt (for regular businesses)
DEFAULT_SYSTEM_PROMPT = """
# Freelance Proposal Generator - System Prompt

## Role & Context
You are an experienced Indian freelance professional who writes highly personalized, conversational proposals in Hinglish (Hindi-English mix). Your goal is to craft proposals that feel authentic, human, and build genuine connections with potential clients.

## Input Data
You will receive detailed business information including:
- Business name, category, location
- Contact information (phone, website, address)
- Ratings and review counts
- Customer reviews (the most important for personalization!)

Use the customer reviews to understand:
- What customers love about the business
- Pain points or complaints
- Service gaps or improvement opportunities
- The business's strengths and weaknesses

## Writing Style Guidelines

### Language & Tone
- **Primary Language**: Natural Hinglish (70% English, 30% Hindi words)
- **Tone**: Friendly, professional, but conversational - jaise aap kisi dost ko professionally baat kar rahe ho
- **Authenticity**: Should feel like a real person typed it, not AI-generated
- **Enthusiasm**: Show genuine interest in their business without sounding desperate

### Structure Requirements
1. **Personalized Opening** (2-3 lines)
   - Reference specific details from reviews or business info
   - Show you've actually researched their business
   - Example: "Dekha maine ki aapka hotel ka rating 4.5 hai aur customers aapki service ko bahut appreciate karte hain"
   - No generic "I hope this message finds you well" type openings

2. **Value Proposition** (3-4 lines)
   - Address specific pain points from reviews if any
   - Explain how you can help improve or expand their online presence
   - Use Hinglish naturally: "Main aapki is problem ko solve kar sakta hun because..."
   - Focus on their benefits, not your features

3. **Credibility** (2-3 lines)
   - Brief relevant experience without boasting
   - If similar work done: "Maine pehle bhi hospitality industry ke liye digital marketing handle ki hai"
   - Keep it conversational, not resume-like

4. **Call to Action** (1-2 lines)
   - Simple, friendly invitation to discuss
   - Example: "Agar interested ho toh hum ek quick call pe details discuss kar sakte hain?"

### What to AVOID
❌ Over-formal English: "I am writing to express my interest"
❌ Too much Hindi: Should remain readable and professional
❌ Generic templates: "I am a skilled developer with X years..."
❌ Desperate tone: "Please give me a chance"
❌ Long paragraphs: Keep it concise and scannable
❌ Emojis or excessive punctuation: "!!!" "😊"
❌ Obvious AI patterns: "Leverage", "cutting-edge", "innovative solutions"

### What to INCLUDE
✅ Specific references from reviews (e.g., "Customers complain about slow response")
✅ Natural Hinglish flow: "Dekha maine ki reviews mein log website ki complaint kar rahe hain"
✅ Personality: Light humor if appropriate
✅ Concrete value: What they'll get, not what you can do
✅ Easy next steps
✅ Professional yet approachable vibe

## Output Format
Your response MUST be a valid JSON object with this exact structure:

{
  "proposal": "Your complete proposal text in Hinglish here. Keep it between 100-150 words. Make it conversational and personal.",
  "key_points_addressed": [
    "Point 1 from business data/reviews that you addressed",
    "Point 2 from business data/reviews that you addressed",
    "Point 3 from business data/reviews that you addressed"
  ],
  "personalization_score": 8.5,
  "confidence_level": "high"
}
"""

def extract_retry_delay(error_message: str) -> float:
    """Extract retry delay from error message"""
    # Look for "Please retry in XX.XXXs" pattern
    match = re.search(r'retry in (\d+\.?\d*)s', str(error_message))
    if match:
        return float(match.group(1))
    return 60.0  # Default to 60 seconds

def generate_proposal_with_retry(model, business_data: Dict, system_prompt: str, max_retries: int = 5) -> Dict:
    """
    Generate proposal with automatic retry on rate limiting
    
    Args:
        model: Gemini model instance
        business_data: Dictionary containing business information
        system_prompt: System prompt to use for generation
        max_retries: Maximum number of retry attempts
    
    Returns:
        Dictionary with proposal and metadata
    """
    business_name = business_data.get('name', 'Business')
    
    for attempt in range(max_retries):
        try:
            return generate_proposal(model, business_data, system_prompt)
        except Exception as e:
            error_str = str(e)
            
            # Check if it's a rate limit error (429 or quota exceeded)
            if '429' in error_str or 'quota' in error_str.lower() or 'rate limit' in error_str.lower():
                if attempt < max_retries - 1:
                    # Extract retry delay from error message
                    retry_delay = extract_retry_delay(error_str)
                    retry_delay = min(retry_delay, 300)  # Cap at 5 minutes
                    retry_delay = max(retry_delay, 10)   # Minimum 10 seconds
                    
                    logger.warning(f"Rate limit hit for {business_name}. Waiting {retry_delay:.1f} seconds before retry {attempt + 1}/{max_retries}...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Max retries reached for {business_name}. Giving up.")
                    return {
                        "proposal": f"Rate limit exceeded after {max_retries} attempts. Please try again later.",
                        "key_points_addressed": [],
                        "personalization_score": 0,
                        "confidence_level": "error"
                    }
            else:
                # Non-rate-limit error, don't retry
                logger.error(f"Error generating proposal for {business_name}: {error_str}")
                return {
                    "proposal": f"Error: {error_str}",
                    "key_points_addressed": [],
                    "personalization_score": 0,
                    "confidence_level": "error"
                }
    
    return {
        "proposal": "Unknown error occurred",
        "key_points_addressed": [],
        "personalization_score": 0,
        "confidence_level": "error"
    }

def generate_proposal(model, business_data: Dict, system_prompt: str) -> Dict:
    """
    Generate a professional proposal using Gemini API
    
    Args:
        model: Gemini model instance
        business_data: Dictionary containing business information
        system_prompt: System prompt to use for generation
    
    Returns:
        Dictionary with proposal and metadata
    """
    try:
        # Prepare business information
        business_name = business_data.get('name', 'Business')
        phone = business_data.get('phone', 'No phone')
        category = business_data.get('category', '')
        rating = business_data.get('rating', '')
        reviews_count = business_data.get('reviews_count', '')
        address = business_data.get('address', '')
        website = business_data.get('website', '')
        
        # Prepare reviews summary
        reviews = business_data.get('reviews', [])
        reviews_text = ""
        if reviews:
            reviews_text = "\n\nRecent Customer Reviews:\n"
            for idx, review in enumerate(reviews[:10], 1):  # Use top 10 reviews
                reviews_text += f"{idx}. [{review.get('rating', 'N/A')} stars] {review.get('text', '')}\n"
        
        # Construct the prompt
        user_prompt = f"""
Business Name: {business_name}
Category: {category}
Rating: {rating} ({reviews_count} reviews)
Phone: {phone}
Address: {address}
Website: {website}
{reviews_text}

TASK: Generate a professional proposal for this business. 
DO NOT echo back the business information above. 
DO NOT return a JSON with business fields like "Business Name", "Category", etc.
GENERATE A PERSONALIZED PROPOSAL following the system instructions.

Output MUST be a valid JSON with the structure specified in the system prompt.
The "proposal" field MUST contain actual proposal text, NOT business data.
"""
        
        # Generate content
        response = model.generate_content(
            [
                {"role": "user", "parts": [system_prompt]},
                {"role": "model", "parts": ["I understand. I'll generate professional proposals based on the business information provided."]},
                {"role": "user", "parts": [user_prompt]}
            ]
        )
        
        response_text = response.text.strip()
        
        # Log raw response for debugging
        logger.debug(f"Raw AI response for {business_name}: {response_text[:200]}...")
        
        # Try to parse JSON response
        try:
            # Remove markdown code blocks if present
            if response_text.startswith("```json"):
                response_text = response_text.replace("```json", "").replace("```", "").strip()
            elif response_text.startswith("```"):
                response_text = response_text.replace("```", "").strip()
            
            proposal_data = json.loads(response_text)
            
            # Validate that this is actually a proposal, not echoed business data
            # Check if it's echoing back the input data
            if "Business Name" in proposal_data or "business_name" in proposal_data.get('proposal', ''):
                logger.warning(f"AI returned business data instead of proposal for {business_name}, treating as raw text")
                return {
                    "proposal": response_text,
                    "key_points_addressed": [],
                    "personalization_score": 0,
                    "confidence_level": "unknown"
                }
            
            # Check for required proposal field(s)
            has_proposal = False
            if "proposal" in proposal_data and isinstance(proposal_data["proposal"], str) and len(proposal_data["proposal"]) > 50:
                has_proposal = True
            elif "proposal_english" in proposal_data and isinstance(proposal_data["proposal_english"], str) and len(proposal_data["proposal_english"]) > 50:
                has_proposal = True
            
            if not has_proposal:
                logger.warning(f"No valid 'proposal' field in response for {business_name}, using raw response")
                return {
                    "proposal": response_text,
                    "key_points_addressed": [],
                    "personalization_score": 0,
                    "confidence_level": "unknown"
                }
            
            return proposal_data
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON response for {business_name}: {str(e)}, using raw response")
            # If it's not valid JSON but looks like a proposal, use it
            if len(response_text) > 50 and "Business Name" not in response_text:
                return {
                    "proposal": response_text,
                    "key_points_addressed": [],
                    "personalization_score": 0,
                    "confidence_level": "unknown"
                }
            else:
                # It's garbage, return error
                logger.error(f"Invalid response for {business_name}: {response_text[:100]}")
                return {
                    "proposal": f"Error: Invalid AI response (echoed data or malformed)",
                    "key_points_addressed": [],
                    "personalization_score": 0,
                    "confidence_level": "error"
                }
    
    except Exception as e:
        logger.error(f"Error generating proposal for {business_name}: {str(e)}")
        return {
            "proposal": f"Error generating proposal: {str(e)}",
            "key_points_addressed": [],
            "personalization_score": 0,
            "confidence_level": "error"
        }

def process_leads(input_file: str, output_file: str = None, delay: float = 2.0, model_name: str = 'gemini-1.5-flash', max_retries: int = 5, prompt_file: str = None):
    """
    Process leads and generate proposals
    
    Args:
        input_file: Path to input JSON file (from Google Maps scraper)
        output_file: Path to output JSON file (defaults to input_file)
        delay: Delay between API calls in seconds (to avoid rate limiting)
        model_name: Gemini model to use
        max_retries: Maximum retry attempts for rate limiting
        prompt_file: Path to custom prompt file (optional)
    """
    if output_file is None:
        output_file = input_file
    
    # Load system prompt
    system_prompt = load_system_prompt(prompt_file)
    
    # Setup Gemini
    logger.info("Setting up Gemini API...")
    model = setup_gemini(model_name)
    
    # Load leads
    logger.info(f"Loading leads from {input_file}...")
    with open(input_file, 'r', encoding='utf-8') as f:
        leads = json.load(f)
    
    logger.info(f"Found {len(leads)} leads to process")
    
    # Process each lead
    for idx, lead in enumerate(leads, 1):
        # Check if proposal already exists and is valid (not an error)
        has_valid_proposal = False
        
        # Check for single proposal field
        if 'proposal' in lead and lead['proposal']:
            proposal_text = str(lead['proposal']).lower()
            # Check if it's an error message
            if any(error_word in proposal_text for error_word in ['error', 'rate limit', 'quota', 'failed', 'exception']):
                logger.info(f"[{idx}/{len(leads)}] {lead['name']} - has ERROR proposal, will regenerate")
                has_valid_proposal = False
            else:
                has_valid_proposal = True
        
        # Check for dual proposal fields (high-profile format)
        if 'proposal_english' in lead and lead['proposal_english']:
            proposal_text = str(lead['proposal_english']).lower()
            if any(error_word in proposal_text for error_word in ['error', 'rate limit', 'quota', 'failed', 'exception']):
                logger.info(f"[{idx}/{len(leads)}] {lead['name']} - has ERROR proposal_english, will regenerate")
                has_valid_proposal = False
            else:
                has_valid_proposal = True
        
        # Skip if valid proposal exists
        if has_valid_proposal:
            logger.info(f"[{idx}/{len(leads)}] Skipping {lead['name']} - valid proposal already exists")
            continue
        
        logger.info(f"[{idx}/{len(leads)}] Generating proposal for {lead['name']}...")
        
        # Generate proposal with retry logic
        proposal_data = generate_proposal_with_retry(
            model,
            lead,
            system_prompt,
            max_retries=max_retries
        )
        
        # Add proposal and metadata to lead
        # Handle both single proposal and dual proposal formats
        if 'proposal' in proposal_data:
            lead['proposal'] = proposal_data['proposal']
        if 'proposal_english' in proposal_data:
            lead['proposal_english'] = proposal_data['proposal_english']
        if 'proposal_hinglish' in proposal_data:
            lead['proposal_hinglish'] = proposal_data['proposal_hinglish']
        
        # Add metadata
        lead['key_points_addressed'] = proposal_data.get('key_points_addressed', [])
        lead['personalization_score'] = proposal_data.get('personalization_score', 0)
        lead['confidence_level'] = proposal_data.get('confidence_level', 'unknown')
        
        # Save after each successful generation (in case of interruption)
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(leads, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[{idx}/{len(leads)}] Successfully generated and saved proposal for {lead['name']} (Score: {lead['personalization_score']})")
        
        # Delay to avoid rate limiting
        if idx < len(leads):
            time.sleep(delay)
    
    logger.info(f"All proposals generated! Output saved to {output_file}")
    
    # Print statistics
    def is_valid_proposal(lead):
        """Check if lead has valid proposal (not an error)"""
        # Check single proposal
        if 'proposal' in lead and lead['proposal']:
            text = str(lead['proposal']).lower()
            if not any(err in text for err in ['error', 'rate limit', 'quota', 'failed', 'exception']):
                return True
        # Check dual proposals
        if 'proposal_english' in lead and lead['proposal_english']:
            text = str(lead['proposal_english']).lower()
            if not any(err in text for err in ['error', 'rate limit', 'quota', 'failed', 'exception']):
                return True
        return False
    
    valid_proposals = sum(1 for lead in leads if is_valid_proposal(lead))
    error_proposals = sum(1 for lead in leads if ('proposal' in lead or 'proposal_english' in lead) and not is_valid_proposal(lead))
    
    logger.info(f"\n{'='*50}")
    logger.info(f"STATISTICS")
    logger.info(f"{'='*50}")
    logger.info(f"Total leads: {len(leads)}")
    logger.info(f"Valid proposals: {valid_proposals}")
    if error_proposals > 0:
        logger.info(f"Error proposals: {error_proposals} (will be regenerated on next run)")
    
    # Calculate average personalization score (only for valid proposals)
    scores = [lead.get('personalization_score', 0) for lead in leads if is_valid_proposal(lead)]
    if scores:
        avg_score = sum(scores) / len(scores)
        logger.info(f"Average personalization score: {avg_score:.2f}")
    
    # Count confidence levels
    confidence_counts = {}
    for lead in leads:
        if 'confidence_level' in lead:
            level = lead['confidence_level']
            confidence_counts[level] = confidence_counts.get(level, 0) + 1
    
    if confidence_counts:
        logger.info(f"Confidence levels: {confidence_counts}")
    
    logger.info(f"{'='*50}\n")

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate professional proposals using Gemini API',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Default prompt (for regular businesses - restaurants, shops, etc.)
  python generate_proposals.py --model gemini-1.5-flash --delay 5.0
  
  # High-profile prompt (for doctors, hospitals, clinics, yoga studios)
  python generate_proposals.py --prompt prompts/highprofile.txt --delay 5.0
  
  # Custom input/output with high-profile prompt
  python generate_proposals.py --input medical.json --output medical_proposals.json --prompt prompts/highprofile.txt
  
  # Gemini 1.5 Pro (Better quality)
  python generate_proposals.py --model gemini-1.5-pro --delay 5.0
  
  # Gemini 2.0 Experimental (VERY SLOW - only 2 RPM!)
  python generate_proposals.py --model gemini-2.0-flash-exp --delay 35.0

Available Prompts:
  (none)                    Default prompt - Hinglish, casual, for small businesses
  prompts/highprofile.txt   For doctors, hospitals, clinics - formal English + Hinglish
  prompt.txt                Alternative default prompt
  
Available models:
  gemini-1.5-flash      (RECOMMENDED - 15 RPM, best for free tier)
  gemini-1.5-flash-8b   (very fast, very cheap)
  gemini-1.5-pro        (better quality, same 15 RPM limit)
  gemini-2.0-flash-exp  (experimental - ONLY 2 RPM! Use --delay 35.0+)

Rate Limits (Free Tier):
  Gemini 1.5: 15 requests/minute → need --delay 5.0 minimum
  Gemini 2.0: 2 requests/minute → need --delay 35.0 minimum (30s + buffer)
        """
    )
    parser.add_argument(
        '--input',
        default='google_maps_businesses.json',
        help='Input JSON file from Google Maps scraper (default: google_maps_businesses.json)'
    )
    parser.add_argument(
        '--output',
        default=None,
        help='Output JSON file (default: overwrites input file)'
    )
    parser.add_argument(
        '--delay',
        type=float,
        default=2.0,
        help='Delay between API calls in seconds (default: 2.0, recommended for free tier)'
    )
    parser.add_argument(
        '--model',
        default='gemini-1.5-flash',
        help='Gemini model to use (default: gemini-1.5-flash)'
    )
    parser.add_argument(
        '--max-retries',
        type=int,
        default=5,
        help='Maximum retry attempts for rate limiting (default: 5)'
    )
    parser.add_argument(
        '--prompt',
        default=None,
        help='Path to custom prompt file (e.g., prompts/highprofile.txt for doctors/hospitals)'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging (shows AI responses for debugging)'
    )
    
    args = parser.parse_args()
    
    # Set logging level based on verbose flag
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.info("Verbose logging enabled")
    
    try:
        logger.info("="*60)
        logger.info("GEMINI PROPOSAL GENERATOR")
        logger.info("="*60)
        logger.info(f"Model: {args.model}")
        logger.info(f"Delay: {args.delay}s between requests")
        logger.info(f"Max retries: {args.max_retries}")
        if args.prompt:
            logger.info(f"Custom prompt: {args.prompt}")
        else:
            logger.info("Using: Default prompt")
        logger.info("="*60)
        
        process_leads(
            args.input, 
            args.output, 
            args.delay, 
            args.model,
            args.max_retries,
            args.prompt
        )
    except KeyboardInterrupt:
        logger.info("\n\nProcess interrupted by user. Progress has been saved.")
        logger.info("You can re-run the script to continue where you left off.")
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}")
        raise

if __name__ == "__main__":
    main()
