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
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import re

# Setup logging
logging.basicConfig(
    level=logging.INFO,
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
        self.driver = None
        self.headless = headless
        self.setup_driver()
    
    def setup_driver(self):
        """Setup Chrome driver with options"""
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument('--headless')
        
        # Additional options for stability
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--start-maximized')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        self.driver = webdriver.Chrome(options=chrome_options)
        
        # Try to maximize window, but don't fail if it doesn't work
        try:
            self.driver.maximize_window()
        except Exception as e:
            logger.warning(f"Could not maximize window: {str(e)}")
            try:
                # Fallback: set a large window size
                self.driver.set_window_size(1920, 1080)
            except:
                pass
        
        logger.info("Chrome driver initialized successfully")
    
    def scroll_sidebar(self, scroll_pause_time=3):
        """Scroll the results sidebar to load all businesses - AGGRESSIVE MODE"""
        try:
            # Find the scrollable element (the results panel)
            scrollable_div = self.driver.find_element(By.CSS_SELECTOR, 'div[role="feed"]')
            
            last_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_div)
            scroll_attempts = 0
            max_scrolls = 50  # Limit scrolls to load more businesses
            no_change_count = 0  # Track consecutive scrolls with no height change
            max_no_change = 5  # Only stop after 5 consecutive scrolls with no change
            
            while scroll_attempts < max_scrolls:
                # Scroll down aggressively
                self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_div)
                time.sleep(scroll_pause_time)  # Give Google Maps time to load
                
                # Calculate new scroll height
                new_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_div)
                
                if new_height == last_height:
                    no_change_count += 1
                    logger.info(f"Scrolled {scroll_attempts + 1} times... (no new content: {no_change_count}/{max_no_change})")
                    
                    # Only stop if height hasn't changed for several consecutive attempts
                    if no_change_count >= max_no_change:
                        logger.info(f"No new content after {max_no_change} attempts, stopping scroll")
                        break
                else:
                    # Height changed, reset counter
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
            # Wait for results to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="feed"]'))
            )
            
            # Scroll to load all results
            self.scroll_sidebar()
            
            # Find all business listing links
            links = []
            
            # Try multiple selectors for business links
            selectors = [
                'a[href*="/maps/place/"]',
                'a.hfpxzc',  # Common class for business links
                'div[role="feed"] a'
            ]
            
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        href = element.get_attribute('href')
                        if href and '/maps/place/' in href and href not in links:
                            links.append(href)
                    
                    if links:
                        break  # If we found links, no need to try other selectors
                        
                except Exception as e:
                    continue
            
            logger.info(f"Found {len(links)} business listings")
            return list(set(links))  # Remove duplicates
            
        except Exception as e:
            logger.error(f"Error extracting business links: {str(e)}")
            return []
    
    def extract_reviews(self, max_reviews=15):
        """Extract top reviews from the business page"""
        reviews = []
        
        try:
            # Click on reviews tab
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
            
            # Scroll to load more reviews
            scrollable_div = None
            try:
                # Find the scrollable reviews container
                scrollable_div = self.driver.find_element(By.CSS_SELECTOR, 'div.m6QErb.DxyBCb.kA9KIf.dS8AEf')
            except:
                try:
                    scrollable_div = self.driver.find_element(By.CSS_SELECTOR, 'div[role="main"]')
                except:
                    logger.warning("  → Could not find scrollable reviews container")
            
            if scrollable_div:
                # Scroll to load reviews (only need a few scrolls for top 15)
                for i in range(3):  # Scroll 3 times - enough for top 15 reviews
                    self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_div)
                    time.sleep(1)
            
            # Expand "More" buttons to get full review text
            try:
                more_buttons = self.driver.find_elements(By.CSS_SELECTOR, 'button.w8nwRe.kyuRq')
                logger.info(f"  → Expanding {min(len(more_buttons), max_reviews)} review texts...")
                for button in more_buttons[:max_reviews]:  # Limit expansion
                    try:
                        button.click()
                        time.sleep(0.3)
                    except:
                        pass
            except:
                pass
            
            # Extract review elements
            review_elements = self.driver.find_elements(By.CSS_SELECTOR, 'div.jftiEf')
            
            for review_elem in review_elements[:max_reviews]:
                try:
                    review_data = {
                        'author': '',
                        'rating': '',
                        'date': '',
                        'text': ''
                    }
                    
                    # Author name
                    try:
                        author = review_elem.find_element(By.CSS_SELECTOR, 'div.d4r55')
                        review_data['author'] = author.text.strip()
                    except:
                        pass
                    
                    # Rating
                    try:
                        rating = review_elem.find_element(By.CSS_SELECTOR, 'span.kvMYJc')
                        rating_aria = rating.get_attribute('aria-label')
                        rating_match = re.search(r'(\d+)\s+star', rating_aria)
                        if rating_match:
                            review_data['rating'] = rating_match.group(1)
                    except:
                        pass
                    
                    # Date
                    try:
                        date = review_elem.find_element(By.CSS_SELECTOR, 'span.rsqaWe')
                        review_data['date'] = date.text.strip()
                    except:
                        pass
                    
                    # Review text
                    try:
                        text = review_elem.find_element(By.CSS_SELECTOR, 'span.wiI7pd')
                        review_data['text'] = text.text.strip()
                    except:
                        pass
                    
                    if review_data['text']:  # Only add if there's actual review text
                        reviews.append(review_data)
                        
                except Exception as e:
                    continue
            
            logger.info(f"  → Extracted {len(reviews)} reviews")
            
        except Exception as e:
            logger.warning(f"  → Error extracting reviews: {str(e)}")
        
        return reviews
    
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
            time.sleep(3)  # Wait for page to load
            
            # Extract business name
            try:
                name_element = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'h1.DUwDvf, h1'))
                )
                business_data['name'] = name_element.text.strip()
            except:
                logger.warning(f"Could not extract name from {url}")
            
            # Extract rating and reviews
            try:
                rating_element = self.driver.find_element(By.CSS_SELECTOR, 'div.F7nice span[aria-hidden="true"]')
                business_data['rating'] = rating_element.text.strip()
            except:
                pass
            
            try:
                reviews_element = self.driver.find_element(By.CSS_SELECTOR, 'div.F7nice span span[aria-label*="reviews"]')
                reviews_text = reviews_element.get_attribute('aria-label')
                match = re.search(r'([\d,]+)\s+reviews?', reviews_text)
                if match:
                    business_data['reviews_count'] = match.group(1)
            except:
                pass
            
            # Extract category
            try:
                category_element = self.driver.find_element(By.CSS_SELECTOR, 'button.DkEaL')
                business_data['category'] = category_element.text.strip()
            except:
                pass
            
            # Extract address, phone, website, etc. from info section
            try:
                info_buttons = self.driver.find_elements(By.CSS_SELECTOR, 'button[data-item-id*="address"], button[data-item-id*="phone"], button[data-item-id*="authority"]')
                
                for button in info_buttons:
                    aria_label = button.get_attribute('aria-label') or ''
                    
                    # Address
                    if 'address' in aria_label.lower() or 'Address:' in button.text:
                        business_data['address'] = aria_label.replace('Address: ', '').strip()
                    
                    # Phone
                    if 'phone' in aria_label.lower() or 'Phone:' in button.text:
                        business_data['phone'] = aria_label.replace('Phone: ', '').strip()
                    
                    # Website
                    if 'website' in aria_label.lower() or 'Website:' in button.text:
                        try:
                            link = button.find_element(By.TAG_NAME, 'a')
                            business_data['website'] = link.get_attribute('href')
                        except:
                            pass
                
            except Exception as e:
                logger.warning(f"Error extracting contact info: {str(e)}")
            
            # Alternative method for phone extraction
            if not business_data['phone']:
                try:
                    phone_buttons = self.driver.find_elements(By.CSS_SELECTOR, '[data-tooltip*="Copy phone"]')
                    if phone_buttons:
                        phone_text = phone_buttons[0].get_attribute('data-tooltip')
                        phone_match = re.search(r'[\+\d\s\(\)-]+', phone_text)
                        if phone_match:
                            business_data['phone'] = phone_match.group().strip()
                except:
                    pass
            
            # Alternative method for address
            if not business_data['address']:
                try:
                    address_button = self.driver.find_element(By.CSS_SELECTOR, '[data-item-id="address"]')
                    business_data['address'] = address_button.get_attribute('aria-label').replace('Address: ', '').strip()
                except:
                    pass
            
            # Extract plus code if available
            try:
                plus_code_element = self.driver.find_element(By.CSS_SELECTOR, '[data-item-id="oloc"]')
                business_data['plus_code'] = plus_code_element.text.strip()
            except:
                pass
            
            # Extract coordinates from URL
            try:
                url_match = re.search(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url)
                if url_match:
                    business_data['coordinates'] = {
                        'latitude': url_match.group(1),
                        'longitude': url_match.group(2)
                    }
            except:
                pass
            
            # Extract reviews (top 15 only for speed)
            business_data['reviews'] = self.extract_reviews(max_reviews=15)
            
            logger.info(f"✓ Extracted: {business_data['name']} ({len(business_data['reviews'])} reviews)")
            return business_data
            
        except Exception as e:
            logger.error(f"Error extracting business details from {url}: {str(e)}")
            return business_data
    
    def scrape_from_url(self, maps_url, output_file='google_maps_businesses.json'):
        """Main scraping function"""
        try:
            logger.info(f"Loading Google Maps URL: {maps_url}")
            self.driver.get(maps_url)
            
            # Wait for the page to load
            time.sleep(5)
            
            # Extract all business links
            business_links = self.extract_business_links()
            
            if not business_links:
                logger.warning("No business listings found!")
                return []
            
            # Extract details for each business
            businesses = []
            skipped_no_contact = 0
            
            for idx, link in enumerate(business_links, 1):
                logger.info(f"[{idx}/{len(business_links)}] Scraping business...")
                business_data = self.extract_business_details(link)
                
                # Check if business has contact info (phone OR website)
                has_phone = business_data.get('phone', '').strip()
                has_website = business_data.get('website', '').strip()
                
                if not has_phone and not has_website:
                    logger.warning(f"⚠️  Skipping {business_data.get('name', 'Unknown')} - No contact info (phone/website)")
                    skipped_no_contact += 1
                    time.sleep(1)  # Small delay before next
                    continue
                
                # Add business with contact info
                businesses.append(business_data)
                logger.info(f"✓ Added: {business_data['name']} (Phone: {'Yes' if has_phone else 'No'}, Website: {'Yes' if has_website else 'No'})")
                
                # Save every 10 businesses for review
                if len(businesses) % 10 == 0:
                    self.save_to_json(businesses, output_file)
                    logger.info(f"💾 Progress saved! {len(businesses)} businesses with contact info collected")
                    logger.info(f"📊 Skipped {skipped_no_contact} businesses without contact info")
                
                # Small delay between requests
                time.sleep(2)
            
            # Final summary
            logger.info(f"\n{'='*60}")
            logger.info(f"Scraping completed for this URL!")
            logger.info(f"✓ Collected: {len(businesses)} businesses WITH contact info")
            logger.info(f"⚠️  Skipped: {skipped_no_contact} businesses WITHOUT contact info")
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
        if self.driver:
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
        print("  python google_maps_scraper.py --url 'https://maps.app.goo.gl/q1TZEbSYmBUa2nX29'")
        print("  python google_maps_scraper.py --input urls.txt --output results.json")
        print("  python google_maps_scraper.py --url '...' --max-reviews 100")
        return
    
    scraper = GoogleMapsScraper(headless=args.headless)
    all_businesses = []
    
    try:
        urls = []
        
        if args.url:
            urls = [args.url]
        elif args.input:
            with open(args.input, 'r') as f:
                urls = [line.strip() for line in f if line.strip()]
        
        logger.info(f"Processing {len(urls)} URL(s)")
        
        for idx, url in enumerate(urls, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing URL {idx}/{len(urls)}")
            logger.info(f"{'='*60}")
            
            businesses = scraper.scrape_from_url(url, args.output)
            all_businesses.extend(businesses)
            
            logger.info(f"Scraped {len(businesses)} businesses WITH contact info from this URL")
        
        # Save results
        scraper.save_to_json(all_businesses, args.output)
        
        # Print summary
        logger.info(f"\n{'='*60}")
        logger.info(f"🎉 SCRAPING COMPLETE")
        logger.info(f"{'='*60}")
        logger.info(f"Total businesses scraped: {len(all_businesses)}")
        logger.info(f"Businesses with phone: {sum(1 for b in all_businesses if b.get('phone'))}")
        logger.info(f"Businesses with website: {sum(1 for b in all_businesses if b.get('website'))}")
        logger.info(f"Businesses with BOTH: {sum(1 for b in all_businesses if b.get('phone') and b.get('website'))}")
        logger.info(f"Total reviews extracted: {sum(len(b.get('reviews', [])) for b in all_businesses)}")
        logger.info(f"Average reviews per business: {sum(len(b.get('reviews', [])) for b in all_businesses) / len(all_businesses) if all_businesses else 0:.1f}")
        logger.info(f"Results saved to: {args.output}")
        logger.info(f"{'='*60}")
        
    except KeyboardInterrupt:
        logger.info("\n\nScraping interrupted by user")
    except Exception as e:
        logger.error(f"Error: {str(e)}")
    finally:
        scraper.close()


if __name__ == "__main__":
    main()
