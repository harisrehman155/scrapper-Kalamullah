"""Test undetected-chromedriver to bypass Cloudflare"""
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

def test_access():
    print("Starting undetected Chrome...")
    
    options = uc.ChromeOptions()
    # Don't run headless for Cloudflare bypass
    # options.add_argument('--headless=new')
    
    driver = uc.Chrome(options=options)
    
    try:
        print("Navigating to kalamullah.com/books.html...")
        driver.get('https://www.kalamullah.com/books.html')
        
        # Wait for Cloudflare challenge to pass
        print("Waiting for Cloudflare challenge...")
        time.sleep(10)
        
        title = driver.title
        print(f"Page Title: {title}")
        
        # Check if still on Cloudflare
        if 'Just a moment' in title:
            print("Still on challenge page, waiting more...")
            time.sleep(20)
            title = driver.title
            print(f"New Title: {title}")
        
        # Find all links
        links = driver.find_elements(By.TAG_NAME, 'a')
        print(f"Total links found: {len(links)}")
        
        # Find PDF links
        pdf_links = []
        internal_links = []
        for link in links:
            href = link.get_attribute('href')
            if href:
                if '.pdf' in href.lower():
                    pdf_links.append(href)
                elif href.endswith('.html') and 'kalamullah.com' in href:
                    internal_links.append(href)
        
        print(f"\nPDF links found: {len(pdf_links)}")
        for pdf in pdf_links[:10]:
            print(f"  {pdf}")
        
        print(f"\nInternal .html links: {len(set(internal_links))}")
        for link in sorted(set(internal_links))[:30]:
            print(f"  {link}")
        
        # Save page content
        content = driver.page_source
        with open('books_page.html', 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"\nSaved page content to books_page.html ({len(content)} chars)")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        driver.quit()

if __name__ == "__main__":
    test_access()
