"""
Generate WhatsApp Links with Proposals
Creates clickable WhatsApp links for each business with their personalized proposal
Supports both English and Hinglish proposals
"""

import json
import urllib.parse
import re
from datetime import datetime
import sys

def clean_phone_number(phone):
    """Clean and format phone number for WhatsApp"""
    if not phone:
        return None
    
    # Remove all non-digit characters
    cleaned = re.sub(r'[^\d]', '', phone)
    
    # If it starts with 0, replace with 91 (India)
    if cleaned.startswith('0'):
        cleaned = '91' + cleaned[1:]
    
    # If it doesn't start with country code, add 91
    if not cleaned.startswith('91'):
        cleaned = '91' + cleaned
    
    return cleaned

def generate_whatsapp_link(phone, proposal):
    """Generate WhatsApp link with proposal as message"""
    if not phone or not proposal:
        return None
    
    # Clean phone number
    clean_phone = clean_phone_number(phone)
    if not clean_phone:
        return None
    
    # URL encode the proposal
    encoded_message = urllib.parse.quote(proposal)
    
    # Create WhatsApp link
    whatsapp_link = f"https://wa.me/{clean_phone}?text={encoded_message}"
    
    return whatsapp_link

def main():
    """Main function to process all businesses"""
    
    print("="*80)
    print("WHATSAPP LINK GENERATOR - UPGRADED VERSION")
    print("Supports: English & Hinglish Proposals")
    print("="*80)
    
    # Determine which file to load (medical.json or result.json)
    input_file = 'medical.json'
    fallback_file = 'result.json'
    
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            businesses = json.load(f)
        print(f"✅ Loaded {len(businesses)} businesses from {input_file}")
    except FileNotFoundError:
        try:
            with open(fallback_file, 'r', encoding='utf-8') as f:
                businesses = json.load(f)
            print(f"✅ Loaded {len(businesses)} businesses from {fallback_file}")
        except Exception as e:
            print(f"❌ Error: Could not load {input_file} or {fallback_file}: {str(e)}")
            return
    except Exception as e:
        print(f"❌ Error loading {input_file}: {str(e)}")
        return
    
    # Process each business
    leads_english = []
    leads_hinglish = []
    successful = 0
    skipped = 0
    
    for idx, business in enumerate(businesses, 1):
        name = business.get('name', 'Unknown')
        phone = business.get('phone', '')
        
        # Get proposals - new format (proposal_english, proposal_hinglish) or old format (proposal)
        proposal_english = business.get('proposal_english', '')
        proposal_hinglish = business.get('proposal_hinglish', '')
        proposal_old = business.get('proposal', '')
        
        # Check if we have phone number
        if not phone:
            print(f"⚠️  [{idx}] Skipping {name} - No phone number")
            skipped += 1
            continue
        
        # Check if we have at least one proposal
        has_proposal = proposal_english or proposal_hinglish or proposal_old
        if not has_proposal:
            print(f"⚠️  [{idx}] Skipping {name} - No proposal")
            skipped += 1
            continue
        
        # Use new format if available, otherwise fall back to old format
        if not proposal_english and proposal_old:
            proposal_english = proposal_old
        if not proposal_hinglish and proposal_old:
            proposal_hinglish = proposal_old
        
        # Generate WhatsApp links
        clean_phone = clean_phone_number(phone)
        
        # Create base lead object
        base_lead = {
            'id': idx,
            'name': name,
            'phone': phone,
            'phone_formatted': clean_phone,
            'category': business.get('category', ''),
            'rating': business.get('rating', ''),
            'reviews_count': business.get('reviews_count', ''),
            'address': business.get('address', ''),
            'website': business.get('website', ''),
            'source_url': business.get('url', ''),
            'created_at': datetime.now().isoformat()
        }
        
        # Generate English link
        if proposal_english and clean_phone:
            whatsapp_link_eng = generate_whatsapp_link(phone, proposal_english)
            if whatsapp_link_eng:
                lead_eng = base_lead.copy()
                lead_eng.update({
                    'language': 'English',
                    'proposal': proposal_english,
                    'whatsapp_link': whatsapp_link_eng,
                    'whatsapp_link_short': f"https://wa.me/{clean_phone}"
                })
                leads_english.append(lead_eng)
        
        # Generate Hinglish link
        if proposal_hinglish and clean_phone:
            whatsapp_link_hin = generate_whatsapp_link(phone, proposal_hinglish)
            if whatsapp_link_hin:
                lead_hin = base_lead.copy()
                lead_hin.update({
                    'language': 'Hinglish',
                    'proposal': proposal_hinglish,
                    'whatsapp_link': whatsapp_link_hin,
                    'whatsapp_link_short': f"https://wa.me/{clean_phone}"
                })
                leads_hinglish.append(lead_hin)
        
        if proposal_english or proposal_hinglish:
            successful += 1
            langs = []
            if proposal_english:
                langs.append("EN")
            if proposal_hinglish:
                langs.append("HI")
            print(f"✅ [{idx}] Generated links for {name} ({'+'.join(langs)})")
        else:
            print(f"❌ [{idx}] Failed to generate link for {name}")
            skipped += 1
    
    # Combine all leads
    all_leads = leads_english + leads_hinglish
    
    # Save separate files for each language
    try:
        # Save English leads
        with open('leads_english.json', 'w', encoding='utf-8') as f:
            json.dump(leads_english, f, indent=2, ensure_ascii=False)
        print(f"\n✅ Saved {len(leads_english)} English leads to leads_english.json")
        
        # Save Hinglish leads
        with open('leads_hinglish.json', 'w', encoding='utf-8') as f:
            json.dump(leads_hinglish, f, indent=2, ensure_ascii=False)
        print(f"✅ Saved {len(leads_hinglish)} Hinglish leads to leads_hinglish.json")
        
        # Save combined leads
        with open('leads_all.json', 'w', encoding='utf-8') as f:
            json.dump(all_leads, f, indent=2, ensure_ascii=False)
        print(f"✅ Saved {len(all_leads)} total leads to leads_all.json")
        
        # Also save to leads.json for backward compatibility
        with open('leads.json', 'w', encoding='utf-8') as f:
            json.dump(all_leads, f, indent=2, ensure_ascii=False)
        print(f"✅ Saved combined leads to leads.json (backward compatibility)")
        
    except Exception as e:
        print(f"❌ Error saving files: {str(e)}")
        return
    
    # Print summary
    print(f"\n{'='*80}")
    print(f"📊 SUMMARY")
    print(f"{'='*80}")
    print(f"Total businesses: {len(businesses)}")
    print(f"✅ Successfully processed: {successful}")
    print(f"⚠️  Skipped: {skipped}")
    print(f"Success rate: {(successful/len(businesses)*100):.1f}%")
    print(f"\n📁 Output files:")
    print(f"   • leads_english.json  - {len(leads_english)} English proposals")
    print(f"   • leads_hinglish.json - {len(leads_hinglish)} Hinglish proposals")
    print(f"   • leads_all.json      - {len(all_leads)} combined")
    print(f"   • leads.json          - {len(all_leads)} combined (legacy)")
    print(f"{'='*80}")
    
    # Show sample links
    if leads_english:
        print(f"\n📱 SAMPLE ENGLISH WHATSAPP LINKS:")
        print(f"{'='*80}")
        for lead in leads_english[:2]:
            print(f"\n{lead['name']} ({lead['category']})")
            print(f"Phone: {lead['phone']} → {lead['phone_formatted']}")
            print(f"Proposal preview: {lead['proposal'][:60]}...")
            print(f"Short link: {lead['whatsapp_link_short']}")
            print(f"Full link: {lead['whatsapp_link'][:100]}...")
    
    if leads_hinglish:
        print(f"\n📱 SAMPLE HINGLISH WHATSAPP LINKS:")
        print(f"{'='*80}")
        for lead in leads_hinglish[:2]:
            print(f"\n{lead['name']} ({lead['category']})")
            print(f"Phone: {lead['phone']} → {lead['phone_formatted']}")
            print(f"Proposal preview: {lead['proposal'][:60]}...")
            print(f"Short link: {lead['whatsapp_link_short']}")
            print(f"Full link: {lead['whatsapp_link'][:100]}...")
    
    print(f"\n{'='*80}")
    print(f"✅ Done! You can now use the WhatsApp links from the generated files")
    print(f"💡 Tip: Click on 'whatsapp_link' to open WhatsApp with pre-filled message!")
    print(f"💡 Choose language-specific files based on your outreach strategy")
    print(f"{'='*80}")

if __name__ == "__main__":
    main()
