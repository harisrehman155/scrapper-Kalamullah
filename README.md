# Kalamullah.com PDF Scraper

A robust web scraper for downloading Islamic books from Kalamullah.com with enhanced metadata tracking.

## Features

- **Collection-Level Metadata Tracking**: Automatically extracts collection name, author, volumes, and size information
- **Two-Level Scraping**: Intelligently scrapes both collection pages and individual book detail pages
- **Unique Book Identification**: Generates unique identifiers combining book name and PDF filename
- **Smart Link Detection**: Handles both HTML detail page links and direct PDF links
- **HTTPS-Only Filtering**: Ensures all URLs are secure HTTPS connections
- **Cloudflare Bypass**: Uses undetected-chromedriver to bypass Cloudflare protection
- **Resume Capability**: Can resume interrupted scraping sessions
- **Deduplication**: Never visits the same URL twice

## Installation

### Prerequisites

- Python 3.8 or higher
- Chrome browser installed

### Install Dependencies

```bash
pip install -r requirements.txt
```

## Usage

### Basic Commands

#### 1. Scrape Metadata Only (Test with 10 books)
```bash
python main.py --scrape-only --limit 10
```

#### 2. Scrape All Metadata
```bash
python main.py --scrape-only
```

#### 3. Scrape and Download PDFs (Test with 10 books)
```bash
python main.py --limit 10
```

#### 4. Scrape and Download All PDFs
```bash
python main.py
```

#### 5. Download Only (Using Existing Metadata)
```bash
python main.py --download-only
```

#### 6. Fresh Scrape (Ignore Previous State)
```bash
python main.py --fresh --limit 10
```

### Command-Line Arguments

| Argument | Description |
|----------|-------------|
| `--limit N` | Limit scraping to N books (useful for testing) |
| `--scrape-only` | Only scrape metadata, don't download PDFs |
| `--download-only` | Only download PDFs using existing metadata |
| `--fresh` | Start fresh, ignore any saved state |
| `--start-url URL` | Custom starting URL (default: books.html) |
| `--output DIR` | Output directory (default: kalamullah_books) |

## Output Structure

### Metadata JSON
All scraped book metadata is saved to `kalamullah_books/books_metadata.json`:

```json
{
  "metadata": [
    {
      "book_name": "Belief in Allah",
      "source_url": "https://www.kalamullah.com/belief-in-allah.html",
      "pdf_url": "https://archive.org/download/.../Belief-in-Allah.pdf",
      "unique_book_name": "Belief_in_Allah_Belief_in_Allah_In_the_Light_of_the_Qur_an_and_Sunnah",
      "pdf_filename": "Belief-in-Allah-In-the-Light-of-the-Qur-an-and-Sunnah",
      "collection_name": "Islamic Creed Series",
      "collection_author": "Dr Umar S al-Ashqar",
      "collection_volumes": 8,
      "collection_size": "14 MB",
      "book_summary": "Although the vast majority of mankind believe in a Creator..."
    }
  ],
  "total_count": 10,
  "scraped_at": "2025-12-17T01:07:59.262435"
}
```

### Downloaded PDFs
PDFs are saved with their `unique_book_name` as filename in the output directory.

## How It Works

### 1. Collection Detection
The scraper identifies book collections on the main page (e.g., "Islamic Creed Series") and extracts:
- Collection name
- Author (shared across all books in series)
- Total volumes
- Total size

### 2. Book Detail Scraping
For each book in a collection:
- **HTML Links**: Visits the detail page to extract book-specific title and summary
- **Direct PDF Links**: Uses collection-level information (no detail page visit needed)

### 3. Metadata Extraction
From each book, the scraper extracts:
- Book name
- Book summary
- PDF download URL
- Unique identifier
- Collection metadata

### 4. PDF Download
The downloader:
- Uses undetected-chromedriver to bypass Cloudflare
- Downloads PDFs with proper filenames
- Skips already downloaded files
- Retries failed downloads with browser fallback

## Project Structure

```
scrapping/
├── main.py                 # Main entry point
├── scraper.py             # Web scraping logic
├── downloader.py          # PDF download logic
├── models.py              # Data models
├── requirements.txt       # Python dependencies
├── kalamullah_books/      # Output directory
│   ├── books_metadata.json
│   ├── scraping_state.json
│   └── *.pdf             # Downloaded books
└── README.md
```

## Key Features Explained

### Unique Book Naming
Each book gets a unique identifier by combining:
- Sanitized book name
- PDF filename from URL

Example: `Belief_in_Allah_Belief_in_Allah_In_the_Light_of_the_Qur_an_and_Sunnah`

### Collection Tracking
Books belonging to a series share collection metadata:
- All 8 books in "Islamic Creed Series" have the same `collection_author`: "Dr Umar S al-Ashqar"
- Makes it easy to organize and filter books by series

### Smart Link Handling
The scraper automatically detects:
- **Detail Page Links** (.html) → Visits page to get book-specific info
- **Direct PDF Links** (.pdf) → Uses collection info without extra page visit

### HTTPS-Only Policy
All HTTP URLs are rejected and converted to HTTPS for security.

## Example Workflow

```bash
# Step 1: Test scraping with 10 books
python main.py --scrape-only --limit 10

# Step 2: Review the metadata
cat kalamullah_books/books_metadata.json

# Step 3: Download the 10 PDFs
python main.py --download-only

# Step 4: If satisfied, scrape everything
python main.py --fresh

# Step 5: Check results
ls -lh kalamullah_books/*.pdf
```

## Troubleshooting

### No PDFs Found
If scraping returns 0 PDFs:
1. Increase Cloudflare wait time in `scraper.py` (DELAY_SECONDS)
2. Check if the website structure has changed
3. Try with `--fresh` flag to clear cached state

### Download Failures
If PDFs fail to download:
1. Check your internet connection
2. Verify PDF URLs are accessible
3. The downloader will retry with browser fallback automatically

### Resume Interrupted Scraping
The scraper automatically saves state every 10 pages. Simply run the same command again to resume.

## Dependencies

- `undetected-chromedriver`: Bypass Cloudflare protection
- `beautifulsoup4`: HTML parsing
- `lxml`: Fast XML/HTML parser
- `requests`: HTTP library

See `requirements.txt` for full list.

## License

This project is for educational purposes only. Please respect the website's terms of service and rate limits.

## Contributing

Contributions are welcome! Please ensure:
- Code follows existing style
- New features include documentation
- Test with `--limit 10` before full scrape

## Author

Created for scraping Islamic educational content from Kalamullah.com.
