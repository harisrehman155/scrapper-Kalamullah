"""Kalamullah.com PDF Scraper using undetected-chromedriver"""
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, unquote
import time
import re
from pathlib import Path
from typing import Optional, Tuple
import logging

from models import BookMetadata, ScrapingState

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class KalamullahScraper:
    """Scraper for kalamullah.com PDF books"""
    
    BASE_URL = "https://www.kalamullah.com/books.html"
    DELAY_SECONDS = 3  # Respectful delay between requests
    
    def __init__(self, output_dir: str = "kalamullah_books"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.state_file = self.output_dir / "scraping_state.json"
        self.driver: Optional[uc.Chrome] = None
        self.state = ScrapingState()
        
    def _init_driver(self):
        """Initialize undetected Chrome driver"""
        if self.driver is None:
            logger.info("Initializing Chrome driver...")
            options = uc.ChromeOptions()
            self.driver = uc.Chrome(options=options)
            logger.info("Chrome driver initialized")
    
    def _close_driver(self):
        """Close the Chrome driver"""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
    
    def _normalize_url(self, url: str, base_url: str = None) -> Optional[str]:
        """Normalize URL to absolute canonical HTTPS form"""
        if base_url is None:
            base_url = self.BASE_URL
        
        # 1. Make absolute
        if url.startswith('//'):
            full_url = 'https:' + url
        elif url.startswith('/'):
            full_url = self.BASE_URL + url
        elif not url.startswith('http'):
            # Relative URL
            parsed = urlparse(base_url)
            path = parsed.path
            if '.' in path.split('/')[-1]: 
                path = '/'.join(path.split('/')[:-1]) + '/'
            elif not path.endswith('/'):
                path = path + '/'
            base_dir = f"{parsed.scheme}://{parsed.netloc}{path}"
            full_url = urljoin(base_dir, url)
        else:
            full_url = url
            
        # 2. Canonicalize (Force https and www.kalamullah.com)
        parsed = urlparse(full_url)
        if 'kalamullah.com' in parsed.netloc:
            # Enforce https ONLY
            if parsed.scheme != 'https':
                logger.warning(f"Rejecting HTTP URL: {url}")
                return None
            scheme = 'https'
            # Enforce www
            netloc = 'www.kalamullah.com'
            # Reconstruct
            full_url = f"{scheme}://{netloc}{parsed.path}"
            if parsed.query:
                full_url += f"?{parsed.query}"
        
        return full_url

    
    def _is_pdf_url(self, url: str) -> bool:
        """Check if URL points to a PDF file"""
        return url and url.lower().endswith('.pdf')
    
    def _sanitize_name(self, name: str) -> str:
        """Sanitize name for use in unique identifier"""
        # Remove special characters, replace spaces with underscores
        name = re.sub(r'[^\w\s-]', '', name)
        name = re.sub(r'[\s-]+', '_', name)
        return name.strip('_')
    
    def _extract_pdf_filename(self, pdf_url: str) -> str:
        """Extract PDF filename from URL"""
        path = urlparse(pdf_url).path
        filename = unquote(path.split('/')[-1])
        if filename.lower().endswith('.pdf'):
            filename = filename[:-4]  # Remove .pdf extension
        return filename
    
    def _generate_unique_book_name(self, book_name: str, pdf_url: str) -> str:
        """Generate unique book identifier: sanitized_book_name + pdf_filename"""
        sanitized_book = self._sanitize_name(book_name)
        pdf_filename = self._extract_pdf_filename(pdf_url)
        sanitized_pdf = self._sanitize_name(pdf_filename)
        
        # Combine: book_name + pdf_filename
        unique_name = f"{sanitized_book}_{sanitized_pdf}"
        return unique_name
    
    def _extract_collection_info(self, collection_section) -> dict:
        """Extract collection metadata from a collection section"""
        collection_info = {
            'name': None,
            'author': None,
            'volumes': None,
            'size': None,
            'summary': None
        }
        
        # Find the collection title (usually in h2 or the section header)
        title_elem = collection_section.find('h2', class_='sidetitle')
        if title_elem:
            collection_info['name'] = title_elem.get_text(strip=True)
        
        # Extract author, volumes, size from text like "Author: Dr Umar S al-Ashqar | Volumes: 8 | Size: 14 MB"
        section_text = collection_section.get_text()
        
        # Author pattern
        author_match = re.search(r'Author:\s*([^|\n]+)', section_text, re.IGNORECASE)
        if author_match:
            collection_info['author'] = author_match.group(1).strip()
        
        # Volumes pattern
        volumes_match = re.search(r'Volumes?:\s*(\d+)', section_text, re.IGNORECASE)
        if volumes_match:
            collection_info['volumes'] = int(volumes_match.group(1))
        
        # Size pattern
        size_match = re.search(r'Size:\s*([\d.]+\s*[KMGT]B)', section_text, re.IGNORECASE)
        if size_match:
            collection_info['size'] = size_match.group(1).strip()
        
        # Extract collection summary/description (paragraph text)
        paragraphs = collection_section.find_all('p')
        for p in paragraphs:
            text = p.get_text(strip=True)
            # Look for substantial description text (not just author info)
            if len(text) > 100 and 'author:' not in text.lower():
                collection_info['summary'] = text[:500]  # Limit to 500 chars
                break
        
        return collection_info
    
    def _get_page_content(self, url: str) -> Optional[str]:
        """Fetch page content using Selenium"""
        try:
            logger.info(f"Fetching: {url}")
            self.driver.get(url)
            
            # Wait for page to load and Cloudflare to pass
            time.sleep(self.DELAY_SECONDS)
            
            # Check if still on Cloudflare challenge
            if 'Just a moment' in self.driver.title:
                logger.info("Waiting for Cloudflare challenge...")
                time.sleep(10)
                
            return self.driver.page_source
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None
    
    def _create_metadata_from_pdf_link(self, pdf_url: str, collection_info: dict) -> Optional[BookMetadata]:
        """Create metadata for direct PDF link without visiting detail page"""
        # For direct PDF links, use collection name as book name
        book_name = collection_info.get('name', 'Unknown')
        
        # Use collection summary as book summary
        book_summary = collection_info.get('summary', '')
        
        # Generate unique book name
        unique_book_name = self._generate_unique_book_name(book_name, pdf_url)
        pdf_filename = self._extract_pdf_filename(pdf_url)
        
        # Create metadata
        metadata = BookMetadata(
            book_name=book_name,
            source_url=pdf_url,  # Source URL is the PDF itself
            pdf_url=pdf_url,
            unique_book_name=unique_book_name,
            pdf_filename=pdf_filename,
            collection_name=collection_info.get('name'),
            collection_author=collection_info.get('author'),
            collection_volumes=collection_info.get('volumes'),
            collection_size=collection_info.get('size'),
            book_summary=book_summary
        )
        
        logger.info(f"Direct PDF link: {book_name} -> {pdf_filename}")
        return metadata
    
    def _scrape_book_detail_page(self, detail_url: str, collection_info: dict) -> Optional[BookMetadata]:
        """Visit book detail page and extract metadata"""
        # Check if already visited
        if detail_url in self.state.visited_urls:
            logger.debug(f"Already visited: {detail_url}")
            return None
        
        self.state.visited_urls.add(detail_url)
        
        content = self._get_page_content(detail_url)
        if not content:
            self.state.failed_urls.append(detail_url)
            return None
        
        soup = BeautifulSoup(content, 'lxml')
        
        # Extract book name - try multiple strategies to avoid getting "Related"
        book_name = None
        
        # Strategy 1: Look for the main heading (h1 or first h2 that's NOT "Related")
        main_content = soup.find('div', id='colNormal') or soup.find('td', id='attributes')
        if main_content:
            # Try h1 first
            h1 = main_content.find('h1')
            if h1:
                book_name = h1.get_text(strip=True)
            
            # If no h1, try h2 but skip "Related"
            if not book_name:
                h2_tags = main_content.find_all('h2', class_='sidetitle')
                for h2 in h2_tags:
                    text = h2.get_text(strip=True)
                    if text and text.lower() != 'related':
                        book_name = text
                        break
        
        # Strategy 2: Fallback to page title
        if not book_name:
            title_tag = soup.find('title')
            if title_tag:
                book_name = title_tag.get_text(strip=True).replace(' - Kalamullah.Com', '').replace(' - Kalamullah', '')
        
        # Extract book summary from paragraphs (main description, NOT Related section)
        book_summary = None
        
        # Look for paragraphs in the main content area, before the "Related" section
        if main_content:
            # Find all paragraphs
            paragraphs = main_content.find_all('p')
            for p in paragraphs:
                # Check if this paragraph is before any "Related" heading
                # Get all previous siblings and check for "Related" heading
                is_before_related = True
                for sibling in p.find_next_siblings():
                    if sibling.name in ['h2', 'h3'] and 'related' in sibling.get_text(strip=True).lower():
                        # If we find a "Related" heading as a next sibling, this paragraph is before it
                        break
                
                text = p.get_text(strip=True)
                # Must be substantial text, and not contain "Related"
                if len(text) > 100 and 'related' not in text.lower():
                    book_summary = text[:500]  # Limit to 500 chars
                    break
        
        # Find PDF download link (direct .pdf link, NOT in Related section)
        pdf_url = None
        
        # Look for links before the "Related" section
        if main_content:
            links = main_content.find_all('a', href=True)
            for link in links:
                # Check if link is in or after a "Related" section
                in_related = False
                parent = link.find_parent(['div', 'section'])
                if parent:
                    # Check if any previous sibling heading contains "Related"
                    for prev in parent.find_all_previous(['h2', 'h3'], limit=3):
                        if 'related' in prev.get_text(strip=True).lower():
                            in_related = True
                            break
                
                if in_related:
                    continue
                
                href = link.get('href', '')
                full_url = self._normalize_url(href, detail_url)
                if full_url and self._is_pdf_url(full_url):
                    pdf_url = full_url
                    break  # Take the first PDF link found
        
        if not pdf_url:
            logger.warning(f"No PDF found on detail page: {detail_url}")
            return None
        
        if not book_name or book_name.lower() == 'related':
            # Fallback: extract from PDF filename
            book_name = self._extract_pdf_filename(pdf_url).replace('_', ' ').replace('-', ' ')
        
        # Generate unique book name
        unique_book_name = self._generate_unique_book_name(book_name, pdf_url)
        pdf_filename = self._extract_pdf_filename(pdf_url)
        
        # Create metadata
        metadata = BookMetadata(
            book_name=book_name,
            source_url=detail_url,
            pdf_url=pdf_url,
            unique_book_name=unique_book_name,
            pdf_filename=pdf_filename,
            collection_name=collection_info.get('name'),
            collection_author=collection_info.get('author'),
            collection_volumes=collection_info.get('volumes'),
            collection_size=collection_info.get('size'),
            book_summary=book_summary
        )
        
        logger.info(f"Found book: {book_name} (Collection: {collection_info.get('name', 'N/A')})")
        return metadata
    
    def scrape_with_limit(self, start_url: str = None, limit: int = 10):
        """Scrape main page with collection detection and limit book detail pages"""
        if start_url is None:
            start_url = f"{self.BASE_URL}/books.html"
        
        logger.info(f"Scraping with limit: {limit} books")
        
        try:
            self._init_driver()
            
            # Get main page content
            content = self._get_page_content(start_url)
            if not content:
                logger.error("Failed to get main page content")
                return self.state
            
            soup = BeautifulSoup(content, 'lxml')
            self.state.visited_urls.add(start_url)
            
            # Find all collection sections (tables with id="attributes")
            # We need to filter out the navigation section at the top
            collection_sections = soup.find_all('td', id='attributes')
            
            book_count = 0
            
            for collection_section in collection_sections:
                if book_count >= limit:
                    logger.info(f"Reached limit of {limit} books")
                    break
                
                # Skip navigation sections (they have <div id="nav">)
                if collection_section.find('div', id='nav'):
                    logger.debug("Skipping navigation section")
                    continue
                
                # Extract collection info
                collection_info = self._extract_collection_info(collection_section)
                
                # Only process if we have a collection name
                if not collection_info.get('name'):
                    logger.debug("No collection name found, skipping section")
                    continue
                
                logger.info(f"Processing collection: {collection_info.get('name', 'Unknown')}")
                
                # Find all links in this collection section (both .html detail pages and direct .pdf links)
                book_links = []  # .html detail page links
                pdf_links = []   # Direct .pdf links
                
                lis = collection_section.find_all('li')
                for li in lis:
                    link = li.find('a', href=True)
                    if not link:
                        continue
                    
                    href = link.get('href', '')
                    full_url = self._normalize_url(href, start_url)
                    
                    if not full_url or full_url == start_url:
                        continue
                    
                    # Check if it's a PDF or HTML page
                    if self._is_pdf_url(full_url):
                        # Direct PDF link
                        pdf_links.append(full_url)
                    elif 'kalamullah.com' in full_url and '.html' in full_url:
                        # HTML detail page link
                        book_links.append(full_url)
                
                logger.info(f"Found {len(book_links)} detail page links and {len(pdf_links)} direct PDF links in collection")
                
                # Process HTML detail pages
                for book_url in book_links:
                    if book_count >= limit:
                        break
                    
                    metadata = self._scrape_book_detail_page(book_url, collection_info)
                    if metadata:
                        # Use pdf_url as the key for deduplication
                        if metadata.pdf_url not in self.state.found_pdfs:
                            self.state.found_pdfs[metadata.pdf_url] = metadata
                            book_count += 1
                    
                    time.sleep(self.DELAY_SECONDS)  # Be respectful
                
                # Process direct PDF links (no detail page to visit)
                for pdf_url in pdf_links:
                    if book_count >= limit:
                        break
                    
                    # For direct PDFs, create metadata using collection info
                    metadata = self._create_metadata_from_pdf_link(pdf_url, collection_info)
                    if metadata:
                        if metadata.pdf_url not in self.state.found_pdfs:
                            self.state.found_pdfs[metadata.pdf_url] = metadata
                            book_count += 1
            
            # Save state and metadata
            self.state.save(self.state_file)
            metadata_path = self.state.save_metadata_json(self.output_dir)
            logger.info(f"Scraping complete! Found {len(self.state.found_pdfs)} unique PDFs")
            logger.info(f"Metadata saved to: {metadata_path}")
            
        except Exception as e:
            logger.error(f"Error during scraping: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self._close_driver()
        
        return self.state
    
    def scrape_single_page(self, url: str):
        """Scrape PDFs from a single page only (legacy method - deprecated)"""
        logger.warning("scrape_single_page is deprecated. Use scrape_with_limit instead.")
        return self.scrape_with_limit(url, limit=10)
    
    def scrape(self, start_url: str = None, resume: bool = True, single_page: bool = False, limit: int = None):
        """Start or resume scraping"""
        if start_url is None:
            start_url = f"{self.BASE_URL}/books.html"
        
        # If limit is specified, use the new limited scraping
        if limit:
            return self.scrape_with_limit(start_url, limit)
        
        # If single_page mode, scrape with default limit
        if single_page:
            return self.scrape_with_limit(start_url, limit=10)
        
        # Full scraping mode (all books)
        return self.scrape_with_limit(start_url, limit=9999)  # Large limit for "all"
    
    def get_summary(self) -> dict:
        """Get scraping summary"""
        return {
            'total_pages_visited': len(self.state.visited_urls),
            'total_pdfs_found': len(self.state.found_pdfs),
            'failed_urls': len(self.state.failed_urls),
            'pdfs_with_collection': sum(1 for m in self.state.found_pdfs.values() if m.collection_name),
            'pdfs_with_author': sum(1 for m in self.state.found_pdfs.values() if m.collection_author),
            'pdfs_with_summary': sum(1 for m in self.state.found_pdfs.values() if m.book_summary)
        }


if __name__ == "__main__":
    scraper = KalamullahScraper()
    # Test with first 10 books
    scraper.scrape(limit=10)
    print("\nSummary:", scraper.get_summary())
