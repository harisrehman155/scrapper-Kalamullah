"""Debug script to test collection detection"""
from bs4 import BeautifulSoup
from pathlib import Path

# Load the books_page.html
with open('books_page.html', 'r', encoding='iso-8859-1') as f:
    content = f.read()

soup = BeautifulSoup(content, 'lxml')

# Find all collection sections
collection_sections = soup.find_all('td', id='attributes')
print(f"Found {len(collection_sections)} sections with id='attributes'")

for idx, section in enumerate(collection_sections):
    print(f"\n=== Section {idx + 1} ===")
    
    # Check if navigation
    nav_div = section.find('div', id='nav')
    if nav_div:
        print("  - This is a NAVIGATION section (skipping)")
        continue
    
    # Find h2.sidetitle
    h2 = section.find('h2', class_='sidetitle')
    if h2:
        print(f"  - Collection: {h2.get_text(strip=True)}")
    else:
        print("  - No h2.sidetitle found")
    
    # Find all li elements
    lis = section.find_all('li')
    print(f"  - Found {len(lis)} <li> elements")
    
    # Find links in li elements
    for li_idx, li in enumerate(lis[:3]):  # Only show first 3
        link = li.find('a', href=True)
        if link:
            href = link.get('href', '')
            text = link.get_text(strip=True)
            print(f"    [{li_idx+1}] {text} -> {href}")
