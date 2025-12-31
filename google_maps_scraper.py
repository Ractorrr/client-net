"""
Google Maps Business Scraper
Extracts business information including reviews from Google Maps search results
"""

import json
import time
import logging
from datetime import datetime
from typing import List, Dict
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium. webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import re

# Setup logging
logging.basicConfig(
    level=logging. INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('google_maps_scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class GoogleMapsScraper:
    def __init__(self, headless=False):
        """Initialize the scraper with Chrome driver"""
        self. driver = None
        self.headless = headless
        self.existing_businesses = set()
        self. setup_driver()
    
    def setup_driver(self):
        """Setup Chrome driver with options"""
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument('--headless')
        
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--start-maximized')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10. 0; Win64; x64) AppleWebKit/537. 36 (KHTML, like Gecko) Chrome/120.0.0. 0 Safari/537.36')
        chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        self.driver = webdriver.Chrome(options=chrome_options)
        
        try:
            self. driver.maximize_window()
        except Exception as e:
            logger.warning(f"Could not maximize window: {str(e)}")
            try:
                self. driver.set_window_size(1920, 1080)
            except:
                pass
        
        logger.info("Chrome driver initialized successfully")
    
    def load_existing_businesses(self, filename):
        """Load existing businesses from JSON file to prevent duplicates"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)
                
            for business in existing_data:
                phone = business.get('phone', '').strip(). replace(' ', '').replace('-', '').replace('+', '')
                if phone:
                    self. existing_businesses.add(f"phone:{phone}")
                
                name = business.get('name', '').strip(). lower()
                address = business.get('address', '').strip(). lower()
                if name:
                    self. existing_businesses.add(f"name:{name}")
                    if address:
                        self.existing_businesses.add(f"name_addr:{name}|{address}")
                
                url = business.get('url', '').strip()
                if url:
                    place_id_match = re.search(r'/maps/place/([^/]+)', url)
                    if place_id_match:
                        self.existing_businesses. add(f"url:{place_id_match.group(1)}")
            
            logger.info(f"📋 Loaded {len(existing_data)} existing businesses to prevent duplicates")
            logger.info(f"   Created {len(self.existing_businesses)} unique identifiers")
            return existing_data
            
        except FileNotFoundError:
            logger.info(f"📋 No existing file found at {filename}, starting fresh")
            return []
        except Exception as e:
            logger.warning(f"⚠️  Error loading existing businesses: {str(e)}")
            return []
    
    def is_duplicate(self, business_data):
        """Check if a business already exists using multiple identifiers"""
        phone = business_data. get('phone', '').strip().replace(' ', '').replace('-', '').replace('+', '')
        if phone and f"phone:{phone}" in self.existing_businesses:
            return True, "phone number"
        
        name = business_data. get('name', '').strip().lower()
        if name and f"name:{name}" in self.existing_businesses:
            return True, "name"
        
        address = business_data.get('address', '').strip().lower()
        if name and address and f"name_addr:{name}|{address}" in self.existing_businesses:
            return True, "name and address"
        
        url = business_data. get('url', '').strip()
        if url:
            place_id_match = re. search(r'/maps/place/([^/]+)', url)
            if place_id_match and f"url:{place_id_match. group(1)}" in self.existing_businesses:
                return True, "URL"
        
        return False, None
    
    def add_to_existing_set(self, business_data):
        """Add a new business to the existing set to track within current session"""
        phone = business_data. get('phone', '').strip().replace(' ', '').replace('-', '').replace('+', '')
        if phone:
            self.existing_businesses.add(f"phone:{phone}")
        
        name = business_data.get('name', '').strip().lower()
        address = business_data. get('address', '').strip().lower()
        if name:
            self.existing_businesses.add(f"name:{name}")
            if address:
                self. existing_businesses.add(f"name_addr:{name}|{address}")
        
        url = business_data.get('url', '').strip()
        if url:
            place_id_match = re.search(r'/maps/place/([^/]+)', url)
            if place_id_match:
                self.existing_businesses.add(f"url:{place_id_match. group(1)}")
    
    def scroll_sidebar(self, scroll_pause_time=3):
        """Scroll the results sidebar to load all businesses - AGGRESSIVE MODE"""
        try:
            scrollable_div = self.driver. find_element(By.CSS_SELECTOR, 'div[role="feed"]')
            
            last_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_div)
            scroll_attempts = 0
            max_scrolls = 50
            no_change_count = 0
            max_no_change = 10
            
            while scroll_attempts < max_scrolls:
                self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_div)
                time.sleep(scroll_pause_time)
                
                new_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_div)
                
                if new_height == last_height:
                    no_change_count += 1
                    logger.info(f"Scrolled {scroll_attempts + 1} times...  (no new content: {no_change_count}/{max_no_change})")
                    
                    if no_change_count >= max_no_change:
                        logger. info(f"No new content after {max_no_change} attempts, stopping scroll")
                        break
                else:
                    no_change_count = 0
                    logger.info(f"Scrolled {scroll_attempts + 1} times... ✓ New content loaded!")
                    
                last_height = new_height
                scroll_attempts += 1
            
            logger.info(f"Finished scrolling after {scroll_attempts} attempts")
            
        except Exception as e:
            logger.warning(f"Error while scrolling: {str(e)}")
    
    def extract_business_links(self):
        """Extract all business listing links from the results"""
        try:
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By. CSS_SELECTOR, 'div[role="feed"]'))
            )
            
            self.scroll_sidebar()
            
            links = []
            
            selectors = [
                'a[href*="/maps/place/"]',
                'a. hfpxzc',
                'div[role="feed"] a'
            ]
            
            for selector in selectors:
                try:
                    elements = self.driver. find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        href = element.get_attribute('href')
                        if href and '/maps/place/' in href and href not in links:
                            links.append(href)
                    
                    if links:
                        break
                        
                except Exception as e:
                    continue
            
            logger.info(f"Found {len(links)} business listings")
            return list(set(links))
            
        except Exception as e:
            logger.error(f"Error extracting business links: {str(e)}")
            return []
    
    def extract_reviews(self, max_reviews=15):
        """Extract top reviews from the business page"""
        reviews = []
        
        try:
            try:
                reviews_button = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[aria-label*="Reviews"]'))
                )
                reviews_button.click()
                time.sleep(3)
                logger.info("  → Clicked on reviews tab")
            except:
                logger.warning("  → Could not find/click reviews tab")
                return reviews
            
            scrollable_div = None
            try:
                scrollable_div = self.driver. find_element(By.CSS_SELECTOR, 'div. m6QErb. DxyBCb. kA9KIf. dS8AEf')
            except:
                try:
                    scrollable_div = self.driver.find_element(By.CSS_SELECTOR, 'div[role="main"]')
                except:
                    logger.warning("  → Could not find scrollable reviews container")
            
            if scrollable_div:
                for i in range(3):
                    self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_div)
                    time.sleep(1)
            
            try:
                more_buttons = self.driver. find_elements(By.CSS_SELECTOR, 'button. w8nwRe. kyuRq')
                logger.info(f"  → Expanding {min(len(more_buttons), max_reviews)} review texts...")
                for button in more_buttons[:max_reviews]:
                    try:
                        button.click()
                        time.sleep(0.3)
                    except:
                        pass
            except:
                pass
            
            review_elements = self. driver.find_elements(By.CSS_SELECTOR, 'div.jftiEf')
            
            for review_elem in review_elements[:max_reviews]:
                try:
                    review_data = {
                        'author': '',
                        'rating': '',
                        'date': '',
                        'text': ''
                    }
                    
                    try:
                        author = review_elem.find_element(By. CSS_SELECTOR, 'div. d4r55')
                        review_data['author'] = author.text. strip()
                    except:
                        pass
                    
                    try:
                        rating = review_elem.find_element(By.CSS_SELECTOR, 'span.kvMYJc')
                        rating_aria = rating.get_attribute('aria-label')
                        rating_match = re.search(r'(\d+)\s+star', rating_aria)
                        if rating_match:
                            review_data['rating'] = rating_match.group(1)
                    except:
                        pass
                    
                    try:
                        date = review_elem.find_element(By. CSS_SELECTOR, 'span.rsqaWe')
                        review_data['date'] = date.text. strip()
                    except:
                        pass
                    
                    try:
                        text = review_elem.find_element(By.CSS_SELECTOR, 'span.wiI7pd')
                        review_data['text'] = text.text. strip()
                    except:
                        pass
                    
                    if review_data['text']:
                        reviews.append(review_data)
                        
                except Exception as e:
                    continue
            
            logger.info(f"  → Extracted {len(reviews)} reviews")
            
        except Exception as e:
            logger. warning(f"  → Error extracting reviews: {str(e)}")
        
        return reviews
    
    def extract_website_url(self):
        """Extract website URL using multiple methods - IMPROVED"""
        website = ''
        
        # Method 1: Direct selectors for website link
        website_selectors = [
            'a[data-item-id="authority"]',
            'a[aria-label*="Website"]',
            'a[aria-label*="website"]',
        ]
        
        for selector in website_selectors:
            try:
                elem = self.driver. find_element(By.CSS_SELECTOR, selector)
                href = elem.get_attribute('href')
                if href and 'google.com' not in href:
                    website = href
                    logger.info(f"  → Found website via selector: {selector}")
                    return website
            except:
                continue
        
        # Method 2: Look in info section for any external links
        try:
            info_section = self.driver.find_element(By.CSS_SELECTOR, 'div[role="main"]')
            all_links = info_section.find_elements(By.TAG_NAME, 'a')
            
            for link in all_links:
                href = link.get_attribute('href') or ''
                aria_label = (link.get_attribute('aria-label') or ''). lower()
                
                if href and 'google. com' not in href and 'maps' not in href:
                    if 'website' in aria_label or 'visit' in aria_label:
                        website = href
                        logger.info(f"  → Found website via aria-label")
                        return website
        except:
            pass
        
        # Method 3: Check page source for website pattern
        try:
            page_source = self.driver.page_source
            pattern = r'aria-label="Website[^"]*"[^>]*href="([^"]+)"'
            matches = re.findall(pattern, page_source)
            for match in matches:
                if 'google.com' not in match and 'gstatic' not in match:
                    website = match
                    logger. info(f"  → Found website via page source regex")
                    return website
        except:
            pass
        
        return website
    
    def extract_business_details(self, url):
        """Extract detailed information from a business page"""
        business_data = {
            'name': '',
            'address': '',
            'phone': '',
            'website': '',
            'rating': '',
            'reviews_count': '',
            'category': '',
            'hours': '',
            'price_range': '',
            'plus_code': '',
            'coordinates': {},
            'reviews': [],
            'url': url,
            'scraped_at': datetime.now().isoformat()
        }
        
        try:
            self.driver.get(url)
            time.sleep(3)
            
            # Extract business name
            try:
                name_element = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'h1.DUwDvf, h1'))
                )
                business_data['name'] = name_element.text.strip()
            except:
                logger.warning(f"Could not extract name from {url}")
            
            # Extract rating
            try:
                rating_element = self.driver.find_element(By.CSS_SELECTOR, 'div. F7nice span[aria-hidden="true"]')
                business_data['rating'] = rating_element. text.strip()
            except:
                pass
            
            # Extract reviews count
            try:
                reviews_element = self.driver.find_element(By. CSS_SELECTOR, 'div.F7nice span span[aria-label*="reviews"]')
                reviews_text = reviews_element. get_attribute('aria-label')
                match = re.search(r'([\d,]+)\s+reviews? ', reviews_text)
                if match:
                    business_data['reviews_count'] = match.group(1)
            except:
                pass
            
            # Extract category
            try:
                category_element = self.driver.find_element(By.CSS_SELECTOR, 'button. DkEaL')
                business_data['category'] = category_element. text.strip()
            except:
                pass
            
            # Extract address and phone
            try:
                # Address
                try:
                    address_elem = self.driver. find_element(By.CSS_SELECTOR, 'button[data-item-id="address"]')
                    aria_label = address_elem.get_attribute('aria-label') or ''
                    business_data['address'] = aria_label.replace('Address: ', '').strip()
                except:
                    pass
                
                # Phone
                try:
                    phone_elem = self.driver. find_element(By.CSS_SELECTOR, 'button[data-item-id*="phone"]')
                    aria_label = phone_elem.get_attribute('aria-label') or ''
                    business_data['phone'] = aria_label.replace('Phone: ', '').strip()
                except:
                    pass
                
            except Exception as e:
                logger.warning(f"Error extracting contact info: {str(e)}")
            
            # Extract website URL - IMPROVED METHOD
            business_data['website'] = self.extract_website_url()
            
            # Alternative phone extraction if not found
            if not business_data['phone']:
                try:
                    phone_buttons = self.driver. find_elements(By.CSS_SELECTOR, '[data-tooltip*="Copy phone"]')
                    if phone_buttons:
                        phone_text = phone_buttons[0].get_attribute('data-tooltip')
                        phone_match = re. search(r'[\+\d\s\(\)-]+', phone_text)
                        if phone_match:
                            business_data['phone'] = phone_match.group(). strip()
                except:
                    pass
            
            # Extract plus code
            try:
                plus_code_element = self.driver. find_element(By.CSS_SELECTOR, '[data-item-id="oloc"]')
                business_data['plus_code'] = plus_code_element.text.strip()
            except:
                pass
            
            # Extract coordinates from URL
            try:
                url_match = re. search(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url)
                if url_match:
                    business_data['coordinates'] = {
                        'latitude': url_match.group(1),
                        'longitude': url_match.group(2)
                    }
            except:
                pass
            
            # Extract reviews
            business_data['reviews'] = self.extract_reviews(max_reviews=15)
            
            logger.info(f"✓ Extracted: {business_data['name']} | Phone: {'Yes' if business_data['phone'] else 'No'} | Website: {'Yes' if business_data['website'] else 'No'}")
            return business_data
            
        except Exception as e:
            logger.error(f"Error extracting business details from {url}: {str(e)}")
            return business_data
    
    def scrape_from_url(self, maps_url, output_file='google_maps_businesses.json', existing_data=None):
        """Main scraping function with duplicate detection"""
        try:
            logger.info(f"Loading Google Maps URL: {maps_url}")
            self. driver.get(maps_url)
            
            time.sleep(5)
            
            business_links = self.extract_business_links()
            
            if not business_links:
                logger.warning("No business listings found!")
                return []
            
            businesses = []
            skipped_no_contact = 0
            skipped_duplicate = 0
            skipped_website = 0
            
            for idx, link in enumerate(business_links, 1):
                logger.info(f"[{idx}/{len(business_links)}] Scraping business...")
                business_data = self. extract_business_details(link)
                
                has_phone = business_data.get('phone', '').strip()
                has_website = business_data. get('website', '').strip()
                
                if has_website:
                    logger.warning(f"⚠️  Skipping {business_data. get('name', 'Unknown')} - Already has website")
                    skipped_website += 1
                    time.sleep(1)
                    continue

                if not has_phone:
                    logger.warning(f"⚠️  Skipping {business_data. get('name', 'Unknown')} - No phone number")
                    skipped_no_contact += 1
                    time.sleep(1)
                    continue
                
                is_dup, dup_reason = self.is_duplicate(business_data)
                if is_dup:
                    logger. warning(f"🔄 DUPLICATE: {business_data. get('name', 'Unknown')} (matched by {dup_reason})")
                    skipped_duplicate += 1
                    time.sleep(1)
                    continue
                
                businesses.append(business_data)
                self.add_to_existing_set(business_data)
                logger.info(f"✓ Added: {business_data['name']}")
                
                if len(businesses) % 10 == 0:
                    save_data = (existing_data or []) + businesses
                    self.save_to_json(save_data, output_file)
                    logger.info(f"💾 Progress saved!  {len(businesses)} NEW businesses collected")
                
                time.sleep(2)
            
            logger.info(f"\n{'='*60}")
            logger.info(f"Scraping completed for this URL!")
            logger.info(f"✓ New businesses: {len(businesses)}")
            logger.info(f"⚠️  Skipped (has website): {skipped_website}")
            logger.info(f"⚠️  Skipped (no phone): {skipped_no_contact}")
            logger.info(f"🔄 Skipped (duplicates): {skipped_duplicate}")
            logger.info(f"{'='*60}\n")
            
            return businesses
            
        except Exception as e:
            logger.error(f"Error during scraping: {str(e)}")
            return []
    
    def save_to_json(self, data, filename='google_maps_businesses.json'):
        """Save scraped data to JSON file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info(f"Data saved to {filename}")
        except Exception as e:
            logger.error(f"Error saving data: {str(e)}")
    
    def close(self):
        """Close the browser"""
        if self. driver:
            self.driver.quit()
            logger.info("Browser closed")


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Scrape business data from Google Maps')
    parser.add_argument('--url', help='Google Maps search URL (shortened or full)')
    parser.add_argument('--input', help='Text file containing multiple Google Maps URLs (one per line)')
    parser.add_argument('--output', default='google_maps_businesses.json', help='Output JSON file')
    parser.add_argument('--headless', action='store_true', help='Run browser in headless mode')
    parser.add_argument('--max-reviews', type=int, default=15, help='Maximum reviews to extract per business (default: 15)')
    
    args = parser.parse_args()
    
    if not args.url and not args.input:
        print("Error: Please provide either --url or --input parameter")
        print("\nExamples:")
        print("  python bak_google. py --url 'https://maps.app.goo.gl/q1TZEbSYmBUa2nX29'")
        print("  python bak_google.py --input urls.txt --output results.json")
        return
    
    scraper = GoogleMapsScraper(headless=args.headless)
    
    existing_businesses = scraper.load_existing_businesses(args. output)
    new_businesses = []
    
    try:
        urls = []
        
        if args.url:
            urls = [args.url]
        elif args. input:
            with open(args.input, 'r') as f:
                urls = [line. strip() for line in f if line.strip()]
        
        logger.info(f"Processing {len(urls)} URL(s)")
        
        for idx, url in enumerate(urls, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing URL {idx}/{len(urls)}")
            logger.info(f"{'='*60}")
            
            businesses = scraper.scrape_from_url(url, args. output, existing_businesses)
            new_businesses.extend(businesses)
            
            logger.info(f"Scraped {len(businesses)} NEW businesses from this URL")
        
        all_businesses = existing_businesses + new_businesses
        
        scraper.save_to_json(all_businesses, args.output)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"🎉 SCRAPING COMPLETE")
        logger.info(f"{'='*60}")
        logger.info(f"Existing businesses (before): {len(existing_businesses)}")
        logger.info(f"NEW businesses (this batch): {len(new_businesses)}")
        logger.info(f"Total businesses (after): {len(all_businesses)}")
        logger.info(f"")
        logger.info(f"Statistics:")
        logger. info(f"  - With phone: {sum(1 for b in all_businesses if b.get('phone'))}")
        logger. info(f"  - With website: {sum(1 for b in all_businesses if b.get('website'))}")
        logger.info(f"  - With BOTH: {sum(1 for b in all_businesses if b. get('phone') and b.get('website'))}")
        logger.info(f"  - Total reviews: {sum(len(b.get('reviews', [])) for b in all_businesses)}")
        logger.info(f"")
        logger.info(f"Results saved to: {args.output}")
        logger.info(f"{'='*60}")
        
    except KeyboardInterrupt:
        logger.info("\n\nScraping interrupted by user")
    except Exception as e:
        logger.error(f"Error: {str(e)}")
    finally:
        scraper. close()


if __name__ == "__main__":
    main()