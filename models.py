"""Data models for Kalamullah PDF Scraper"""
from dataclasses import dataclass, field, asdict
from typing import Optional, List
import json
from pathlib import Path
from datetime import datetime


@dataclass
class BookMetadata:
    """Metadata for a PDF book"""
    book_name: str
    source_url: str
    pdf_url: str  # Direct PDF download URL
    unique_book_name: str  # Unique identifier: book_name + pdf_filename
    pdf_filename: str  # Original PDF filename from URL
    collection_name: Optional[str] = None
    collection_author: Optional[str] = None
    collection_volumes: Optional[int] = None
    collection_size: Optional[str] = None
    book_summary: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            "book_name": self.book_name,
            "source_url": self.source_url,
            "pdf_url": self.pdf_url,
            "unique_book_name": self.unique_book_name,
            "pdf_filename": self.pdf_filename,
            "collection_name": self.collection_name if self.collection_name else "",
            "collection_author": self.collection_author if self.collection_author else "",
            "collection_volumes": self.collection_volumes if self.collection_volumes else 0,
            "collection_size": self.collection_size if self.collection_size else "",
            "book_summary": self.book_summary if self.book_summary else ""
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'BookMetadata':
        """Create from dictionary"""
        return cls(
            book_name=data.get('book_name', ''),
            source_url=data.get('source_url', ''),
            pdf_url=data.get('pdf_url', data.get('source_url', '')),  # Backward compatibility
            unique_book_name=data.get('unique_book_name', ''),
            pdf_filename=data.get('pdf_filename', ''),
            collection_name=data.get('collection_name') or None,
            collection_author=data.get('collection_author') or None,
            collection_volumes=data.get('collection_volumes') or None,
            collection_size=data.get('collection_size') or None,
            book_summary=data.get('book_summary') or None
        )


@dataclass 
class ScrapingState:
    """State tracking for the scraper"""
    visited_urls: set = field(default_factory=set)
    pending_urls: list = field(default_factory=list)
    found_pdfs: dict = field(default_factory=dict)  # url -> BookMetadata
    failed_urls: list = field(default_factory=list)
    
    def save(self, path: Path):
        """Save scraping state for resume capability"""
        state = {
            'visited_urls': list(self.visited_urls),
            'pending_urls': self.pending_urls,
            'found_pdfs': {url: meta.to_dict() for url, meta in self.found_pdfs.items()},
            'failed_urls': self.failed_urls
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
    
    def save_metadata_json(self, output_dir: Path) -> Path:
        """Save all metadata to a single consolidated JSON file"""
        metadata_path = output_dir / "books_metadata.json"
        
        # Convert to list of metadata dicts, deduplicated by URL
        metadata_list = [meta.to_dict() for meta in self.found_pdfs.values()]
        
        output = {
            "metadata": metadata_list,
            "total_count": len(metadata_list),
            "scraped_at": datetime.now().isoformat()
        }
        
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        return metadata_path
    
    @classmethod
    def load(cls, path: Path) -> 'ScrapingState':
        """Load state from file"""
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        state = cls()
        state.visited_urls = set(data.get('visited_urls', []))
        state.pending_urls = data.get('pending_urls', [])
        state.found_pdfs = {
            url: BookMetadata.from_dict(meta) 
            for url, meta in data.get('found_pdfs', {}).items()
        }
        state.failed_urls = data.get('failed_urls', [])
        return state
    
    @classmethod
    def load_metadata_json(cls, output_dir: Path) -> List[BookMetadata]:
        """Load metadata from consolidated JSON file"""
        metadata_path = output_dir / "books_metadata.json"
        if not metadata_path.exists():
            return []
        
        with open(metadata_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return [BookMetadata.from_dict(m) for m in data.get('metadata', [])]

