"""Kalamullah PDF Scraper - Main Entry Point"""
import argparse
import json
from pathlib import Path
from datetime import datetime
import logging

from scraper import KalamullahScraper
from downloader import PDFDownloader
from models import ScrapingState

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def generate_report(output_dir: Path, scraper_summary: dict, downloader_summary: dict) -> Path:
    """Generate summary report"""
    report_path = output_dir / "scraping_report.txt"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("KALAMULLAH.COM PDF SCRAPER - SUMMARY REPORT\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 60 + "\n\n")
        
        f.write("SCRAPING SUMMARY\n")
        f.write("-" * 40 + "\n")
        f.write(f"Total pages visited: {scraper_summary.get('total_pages_visited', 0)}\n")
        f.write(f"Total unique PDFs found: {scraper_summary.get('total_pdfs_found', 0)}\n")
        f.write(f"PDFs with author info: {scraper_summary.get('pdfs_with_author', 0)}\n")
        f.write(f"PDFs with summary: {scraper_summary.get('pdfs_with_summary', 0)}\n")
        f.write(f"Failed URLs: {scraper_summary.get('failed_urls', 0)}\n")
        f.write("\n")
        
        f.write("DOWNLOAD SUMMARY\n")
        f.write("-" * 40 + "\n")
        f.write(f"Successfully downloaded: {downloader_summary.get('downloaded', 0)}\n")
        f.write(f"Skipped (already exists): {downloader_summary.get('skipped', 0)}\n")
        f.write(f"Failed downloads: {downloader_summary.get('failed', 0)}\n")
        f.write("\n")
        
        if downloader_summary.get('failed_urls'):
            f.write("FAILED DOWNLOAD URLs:\n")
            f.write("-" * 40 + "\n")
            for url in downloader_summary['failed_urls']:
                f.write(f"  - {url}\n")
        
        f.write("\n" + "=" * 60 + "\n")
        f.write("END OF REPORT\n")
    
    return report_path


def main():
    parser = argparse.ArgumentParser(
        description='Kalamullah.com PDF Scraper',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    # Full scrape and download
  python main.py --scrape-only      # Only scrape metadata (no downloads)
  python main.py --download-only    # Only download (using saved metadata)
  python main.py --fresh            # Start fresh (ignore saved state)
        """
    )
    
    parser.add_argument(
        '--output', '-o',
        default='kalamullah_books',
        help='Output directory (default: kalamullah_books)'
    )
    
    parser.add_argument(
        '--concurrent', '-c',
        type=int,
        default=3,
        help='Number of concurrent downloads (default: 3)'
    )
    
    parser.add_argument(
        '--scrape-only',
        action='store_true',
        help='Only scrape metadata, do not download PDFs'
    )
    
    parser.add_argument(
        '--download-only',
        action='store_true', 
        help='Only download PDFs using existing metadata'
    )
    
    parser.add_argument(
        '--fresh',
        action='store_true',
        help='Start fresh, ignore any saved state'
    )
    
    parser.add_argument(
        '--start-url',
        default='https://www.kalamullah.com/books.html',
        help='Starting URL for scraping'
    )
    
    parser.add_argument(
        '--single-page',
        action='store_true',
        help='Only scrape the start page (do not crawl sub-pages)'
    )
    
    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='Limit number of books to scrape (for testing, e.g., --limit 10)'
    )
    
    args = parser.parse_args()
    
    output_dir = Path(args.output)
    output_dir.mkdir(exist_ok=True)
    
    scraper_summary = {}
    downloader_summary = {}
    found_pdfs = {}
    
    # Phase 1: Scraping
    if not args.download_only:
        logger.info("=" * 50)
        logger.info("PHASE 1: SCRAPING METADATA")
        logger.info("=" * 50)
        
        scraper = KalamullahScraper(output_dir=str(output_dir))
        
        # Determine limit
        scrape_limit = args.limit if args.limit else (10 if args.single_page else None)
        
        # Crawl by default unless --single-page is set
        state = scraper.scrape(
            start_url=args.start_url,
            resume=not args.fresh,
            limit=scrape_limit
        )
        scraper_summary = scraper.get_summary()
        found_pdfs = state.found_pdfs
        
        logger.info(f"\nScraping complete!")
        logger.info(f"Found {len(found_pdfs)} unique PDFs")
    else:
        # Load existing state for download-only mode
        state_file = output_dir / "scraping_state.json"
        if state_file.exists():
            state = ScrapingState.load(state_file)
            found_pdfs = state.found_pdfs
            scraper_summary = {
                'total_pages_visited': len(state.visited_urls),
                'total_pdfs_found': len(found_pdfs),
                'pdfs_with_collection': sum(1 for m in found_pdfs.values() if m.collection_name),
                'pdfs_with_author': sum(1 for m in found_pdfs.values() if m.collection_author),
                'pdfs_with_summary': sum(1 for m in found_pdfs.values() if m.book_summary),
                'failed_urls': len(state.failed_urls)
            }
            logger.info(f"Loaded {len(found_pdfs)} PDFs from saved state")
        else:
            logger.error("No saved state found. Run scraping first.")
            return
    
    # Phase 2: Downloading
    if not args.scrape_only and found_pdfs:
        logger.info("\n" + "=" * 50)
        logger.info("PHASE 2: DOWNLOADING PDFs")
        logger.info("=" * 50)
        
        downloader = PDFDownloader(
            output_dir=str(output_dir),
            delay_seconds=2
        )
        
        # Convert dict to list for downloader
        metadata_list = list(found_pdfs.values())
        downloader.download_all(metadata_list)
        downloader_summary = downloader.get_summary()
    
    # Generate report
    report_path = generate_report(output_dir, scraper_summary, downloader_summary)
    
    logger.info("\n" + "=" * 50)
    logger.info("COMPLETE!")
    logger.info("=" * 50)
    logger.info(f"Output directory: {output_dir.absolute()}")
    logger.info(f"Report: {report_path}")
    
    # Print summary
    print("\n" + "=" * 50)
    print("SUMMARY")
    print("=" * 50)
    print(f"Pages visited: {scraper_summary.get('total_pages_visited', 0)}")
    print(f"PDFs found: {scraper_summary.get('total_pdfs_found', 0)}")
    print(f"Downloaded: {downloader_summary.get('downloaded', 0)}")
    print(f"Skipped: {downloader_summary.get('skipped', 0)}")
    print(f"Failed: {downloader_summary.get('failed', 0)}")


if __name__ == "__main__":
    main()
