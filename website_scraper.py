"""
Website Content Scraper
Reads business data from JSON, scrapes website content, updates same file
"""

import json
import time
import logging
import re
import argparse
import requests
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging. INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('website_scraper.log'),
        logging. StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WebsiteScraper:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.headers = {
            'User-Agent': 'Mozilla/5. 0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0. 0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
    
    def scrape_website(self, url):
        """Scrape content from a website URL"""
        website_data = {
            'url': url,
            'title': '',
            'description': '',
            'keywords': '',
            'headings': [],
            'emails': [],
            'phones': [],
            'social_links': {},
            'about_text': '',
            'services': [],
            'scraped_successfully': False,
            'error': ''
        }
        
        if not url:
            website_data['error'] = 'No URL provided'
            return website_data
        
        try:
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            response = requests.get(
                url, 
                headers=self.headers, 
                timeout=self.timeout, 
                allow_redirects=True
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'lxml')
            
            # Title
            title_tag = soup.find('title')
            if title_tag:
                website_data['title'] = title_tag.get_text().strip()[:200]
            
            # Meta description
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            if meta_desc:
                website_data['description'] = meta_desc.get('content', '').strip()[:500]

            # Keywords
            meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
            if meta_keywords:
                website_data['keywords'] = meta_keywords.get('content', '').strip()[:500]

            # Headings (H1-H3)
            headings = []
            for level in ['h1', 'h2', 'h3']:
                for h in soup.find_all(level):
                    text = h.get_text(strip=True)
                    if len(text) > 5 and len(text) < 100:
                        headings.append(f"{level.upper()}: {text}")
            website_data['headings'] = headings[:10]
            
            # Emails
            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
            emails = set(re.findall(email_pattern, response.text))
            junk_domains = ['example.com', 'domain.com', 'email.com', 'sentry.io', 'wixpress', 'googleapis', 'schema.org']
            filtered_emails = [e for e in emails if not any(x in e.lower() for x in junk_domains)]
            website_data['emails'] = list(filtered_emails)[:5]
            
            # Phones
            phone_pattern = r'[\+]?[(]?[0-9]{1,4}[)]?[-\s\./0-9]{7,}'
            phones = set(re.findall(phone_pattern, response.text))
            cleaned_phones = []
            for phone in phones:
                cleaned = re.sub(r'[^\d+]', '', phone)
                if 10 <= len(cleaned) <= 15:
                    cleaned_phones.append(phone.strip())
            website_data['phones'] = list(set(cleaned_phones))[:5]
            
            # Social links
            social_platforms = {
                'facebook': r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9._-]+',
                'instagram': r'https?://(?:www\.)?instagram\.com/[a-zA-Z0-9._-]+',
                'twitter': r'https?://(?:www\.)?(?:twitter|x)\.com/[a-zA-Z0-9._-]+',
                'linkedin': r'https?://(?:www\.)?linkedin\.com/(?:company|in)/[a-zA-Z0-9._-]+',
                'youtube': r'https?://(?:www\.)?youtube\.com/(?:c/|channel/|@)?[a-zA-Z0-9._-]+',
            }
            
            for platform, pattern in social_platforms.items():
                try:
                    matches = re.findall(pattern, response.text, re.IGNORECASE)
                    if matches:
                        website_data['social_links'][platform] = matches[0]
                except:
                    pass
            
            # About text - Expanded
            about_selectors = [
                '#about', '.about', '.about-us', '.about-section', '#about-us', 
                '.company-info', '.who-we-are', '.mission', '.vision', 
                'section[id*="about"]', 'div[id*="about"]', 'section[class*="about"]', 'div[class*="about"]'
            ]
            about_text = []
            for selector in about_selectors:
                elements = soup.select(selector)
                for elem in elements[:2]:
                    text = elem.get_text(separator=' ', strip=True)
                    if len(text) > 50:
                        about_text.append(text[:500])
            
            if not about_text:
                main_content = soup.select('main p, article p, .content p')
                for p in main_content[:5]:
                    text = p.get_text(strip=True)
                    if len(text) > 50:
                        about_text.append(text[:300])
            
            website_data['about_text'] = ' | '.join(about_text[:3])[:1500]
            
            # Services - Expanded
            service_selectors = [
                '.services li', '.service-item', '.product-item', 'ul.services li',
                '.what-we-do', '.our-services', '.offerings',
                'section[id*="service"]', 'div[id*="service"]'
            ]
            services = []
            for selector in service_selectors:
                elements = soup.select(selector)
                for elem in elements[:10]:
                    text = elem.get_text(strip=True)
                    if text and 10 < len(text) < 100:
                        services.append(text)
            
            website_data['services'] = list(set(services))[:10]
            website_data['scraped_successfully'] = True
            
        except requests.exceptions.Timeout:
            website_data['error'] = 'Timeout'
        except requests.exceptions.RequestException as e:
            website_data['error'] = str(e)[:100]
        except Exception as e:
            website_data['error'] = str(e)[:100]
        
        return website_data


def main():
    parser = argparse. ArgumentParser(description='Scrape website content for businesses in JSON file')
    parser. add_argument('--file', required=True, help='JSON file with business data')
    parser.add_argument('--delay', type=float, default=2, help='Delay between requests (seconds)')
    parser.add_argument('--skip-scraped', action='store_true', help='Skip already scraped websites')
    
    args = parser. parse_args()
    
    try:
        with open(args.file, 'r', encoding='utf-8') as f:
            businesses = json. load(f)
        logger.info(f"Loaded {len(businesses)} businesses from {args.file}")
    except FileNotFoundError:
        logger.error(f"File not found: {args. file}")
        return
    except json. JSONDecodeError as e:
        logger.error(f"Invalid JSON: {e}")
        return
    
    scraper = WebsiteScraper()
    
    total = len(businesses)
    scraped = 0
    skipped_no_website = 0
    skipped_already_done = 0
    failed = 0
    
    for idx, business in enumerate(businesses):
        business_name = business.get('name', 'Unknown')
        website_url = business.get('website', '').strip()
        
        logger.info(f"\n[{idx + 1}/{total}] {business_name}")
        
        if not website_url:
            logger.info(f"  Skipped - No website URL")
            skipped_no_website += 1
            continue
        
        if args.skip_scraped and business.get('website_content', {}).get('scraped_successfully'):
            logger.info(f"  Skipped - Already scraped")
            skipped_already_done += 1
            continue
        
        logger.info(f"  Scraping: {website_url}")
        website_data = scraper.scrape_website(website_url)
        
        business['website_content'] = website_data
        
        if website_data['scraped_successfully']:
            scraped += 1
            logger.info(f"  SUCCESS | Emails: {len(website_data['emails'])} | Phones: {len(website_data['phones'])}")
            if website_data['emails']:
                logger.info(f"    Emails: {website_data['emails']}")
        else:
            failed += 1
            logger.warning(f"  FAILED: {website_data['error']}")
        
        with open(args.file, 'w', encoding='utf-8') as f:
            json.dump(businesses, f, indent=2, ensure_ascii=False)
        
        time.sleep(args. delay)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"COMPLETE")
    logger.info(f"{'='*60}")
    logger.info(f"Total: {total}")
    logger. info(f"Scraped: {scraped}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Skipped (no website): {skipped_no_website}")
    logger.info(f"Skipped (already done): {skipped_already_done}")
    logger.info(f"Emails found: {sum(len(b.get('website_content', {}).get('emails', [])) for b in businesses)}")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    main()