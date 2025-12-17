"""PDF Downloader using Selenium for Cloudflare-protected files"""
import undetected_chromedriver as uc
import requests
from pathlib import Path
from typing import Dict, List, Optional
import logging
import re
import time
from urllib.parse import urlparse, unquote

from models import BookMetadata, ScrapingState

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def sanitize_filename(name: str) -> str:
    """Sanitize filename for Windows/Linux compatibility"""
    invalid_chars = r'[<>:"/\\|?*]'
    name = re.sub(invalid_chars, '_', name)
    name = name.strip(' .')
    if len(name) > 200:
        name = name[:200]
    return name


class PDFDownloader:
    """PDF downloader using Selenium for Cloudflare bypass"""
    
    def __init__(self, output_dir: str = "kalamullah_books", delay_seconds: int = 2):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.delay_seconds = delay_seconds
        self.driver: Optional[uc.Chrome] = None
        self.session: Optional[requests.Session] = None
        self.downloaded: List[str] = []
        self.failed: List[str] = []
        self.skipped: List[str] = []
    
    def _init_driver(self):
        """Initialize undetected Chrome driver"""
        if self.driver is None:
            logger.info("Initializing Chrome driver...")
            options = uc.ChromeOptions()
            # Set download directory
            prefs = {
                "download.default_directory": str(self.output_dir.absolute()),
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "plugins.always_open_pdf_externally": True
            }
            options.add_experimental_option("prefs", prefs)
            
            # Use subprocess to avoid locking issues
            self.driver = uc.Chrome(options=options, use_subprocess=True)
            logger.info("Chrome driver initialized")
    
    def _close_driver(self):
        """Close the Chrome driver"""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
    
    def _get_session_with_cookies(self):
        """Create a requests session with cookies from Selenium"""
        if self.session is None:
            self.session = requests.Session()
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/pdf,*/*',
                'Referer': 'https://www.kalamullah.com/'
            })
        
        if self.driver:
            for cookie in self.driver.get_cookies():
                self.session.cookies.set(cookie['name'], cookie['value'])
        
        return self.session
    
    def _get_filename_from_metadata(self, metadata: BookMetadata) -> str:
        """Generate filename from metadata"""
        # Prefer unique_book_name if available (new format)
        if hasattr(metadata, 'unique_book_name') and metadata.unique_book_name:
            return metadata.unique_book_name
        
        # Fallback: use URL filename to ensure uniqueness and match original file
        pdf_url = getattr(metadata, 'pdf_url', metadata.source_url)
        url_path = urlparse(pdf_url).path
        base_name = unquote(url_path.split('/')[-1])
        
        # Remove extension if present (will be added back later)
        if base_name.lower().endswith('.pdf'):
            base_name = base_name[:-4]
            
        base_name = sanitize_filename(base_name)
        
        # Fallback to book name if URL has no filename
        if not base_name or base_name == '_' or len(base_name) < 2:
            if metadata.book_name:
                base_name = sanitize_filename(metadata.book_name)
            else:
                base_name = f"document_{int(time.time())}"
                
        return base_name
    
    def _download_via_browser(self, url: str, filename: str) -> bool:
        """Download PDF by navigating to it in browser (fallback)"""
        try:
            # Navigate to PDF URL (this will trigger download)
            logger.info(f"Navigating to PDF: {url}")
            self.driver.get(url)
            
            # Check for Cloudflare challenge
            if "Just a moment" in self.driver.title:
                logger.info("Browser hit Cloudflare, waiting for challenge...")
                time.sleep(10)
            
            # Wait for download to start
            time.sleep(5)
            
            # Look for the file (Chrome might name it differently initially)
            # We look for ANY new PDF or matching name
            # Since we can't easily control the name in browser download without complex headers
            # We rely on Chrome's default behavior and then try to rename if needed
            # But simpler: just check if *a* file appeared?
            
            # Better approach: Check for .crdownload files which indicate activity
            start_time = time.time()
            while time.time() - start_time < 300: # 5 min max
                crdownloads = list(self.output_dir.glob("*.crdownload"))
                if crdownloads:
                    # Download in progress
                    time.sleep(2)
                    continue
                
                # Check for files
                # If we used the URL filename, Chrome usually respects it
                expected_path = self.output_dir / f"{filename}.pdf"
                
                # Loose check: check if ANY file with that name exists (ignoring case/sanitization diffs)
                # Or just check if file count increased?
                
                # Let's trust the filename for now
                if expected_path.exists():
                    file_size = expected_path.stat().st_size / 1024 / 1024
                    logger.info(f"Browser Downloaded: {filename} ({file_size:.2f} MB)")
                    return True
                
                # If not found yet, maybe it's done but name is slightly different?
                # Scan for recent PDFs?
                # For now, let's just wait a bit more in case it's small
                if time.time() - start_time > 10 and not crdownloads:
                     # If 10s passed, no crdownload, and file not found -> failed or name mismatch
                     # Try to find matching file by time?
                     recent_files = sorted(self.output_dir.glob("*.pdf"), key=lambda f: f.stat().st_mtime, reverse=True)
                     if recent_files:
                         latest = recent_files[0]
                         if (time.time() - latest.stat().st_mtime) < 20:
                             # Found a very recent file, assume it's this one
                             logger.info(f"Found recent file: {latest.name}")
                             return True
                     
                time.sleep(2)
            
            logger.error(f"Browser download timed out: {filename}")
            return False
            
        except Exception as e:
            logger.error(f"Error downloading via browser {url}: {e}")
            return False
    
    def _download_pdf(self, url: str, filename: str) -> bool:
        """Download PDF using requests with cookies"""
        pdf_path = self.output_dir / f"{filename}.pdf"
        
        try:
            session = self._get_session_with_cookies()
            response = session.get(url, timeout=300, stream=True)
            
            if response.status_code == 200:
                first_bytes = next(response.iter_content(chunk_size=10))
                if not first_bytes.startswith(b'%PDF'):
                    logger.warning(f"Not a valid PDF: {filename}")
                    return False
                
                with open(pdf_path, 'wb') as f:
                    f.write(first_bytes)
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                
                file_size = pdf_path.stat().st_size / 1024 / 1024
                logger.info(f"Downloaded: {filename} ({file_size:.2f} MB)")
                return True
            else:
                logger.error(f"HTTP {response.status_code}: {filename}")
                return False
                
        except Exception as e:
            logger.error(f"Error downloading {filename}: {e}")
            return False
    
    def download_all(self, metadata_list: list[BookMetadata]):
        """Download all PDFs from metadata list"""
        logger.info(f"Starting download of {len(metadata_list)} PDFs")
        
        try:
            self._init_driver()
            
            # Visit main site to get cookies
            logger.info("Getting cookies from main site...")
            self.driver.get("https://www.kalamullah.com/books.html")
            time.sleep(5)
            
            if 'Just a moment' in self.driver.title:
                logger.info("Waiting for Cloudflare...")
                time.sleep(15)
            
            for metadata in metadata_list:
                filename = self._get_filename_from_metadata(metadata)
                pdf_path = self.output_dir / f"{filename}.pdf"
                
                # Get the actual PDF URL
                pdf_url = getattr(metadata, 'pdf_url', metadata.source_url)
                
                if pdf_path.exists():
                    logger.info(f"Skipping (exists): {filename}")
                    self.skipped.append(pdf_url)
                    continue
                
                # Try download via requests first
                success = self._download_pdf(pdf_url, filename)
                
                if success:
                    self.downloaded.append(pdf_url)
                else:
                    # Fallback to browser download if requests failed (likely Cloudflare)
                    logger.info(f"Requests failed. Retrying with browser: {filename}")
                    if self._download_via_browser(pdf_url, filename):
                        self.downloaded.append(pdf_url)
                    else:
                        self.failed.append(pdf_url)
                
                time.sleep(self.delay_seconds)
            
        finally:
            self._close_driver()
        
        logger.info(f"\nDownload complete!")
        logger.info(f"  Downloaded: {len(self.downloaded)}")
        logger.info(f"  Skipped: {len(self.skipped)}")
        logger.info(f"  Failed: {len(self.failed)}")
    
    def get_summary(self) -> dict:
        return {
            'downloaded': len(self.downloaded),
            'skipped': len(self.skipped),
            'failed': len(self.failed),
            'failed_urls': self.failed
        }
