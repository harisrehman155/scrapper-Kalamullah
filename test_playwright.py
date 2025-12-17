"""Test Playwright access with visible browser"""
import asyncio
from playwright.async_api import async_playwright

async def test_access():
    async with async_playwright() as p:
        # Launch browser - NOT headless so we can see what happens
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        )
        page = await context.new_page()
        
        print("Navigating to kalamullah.com/books.html...")
        try:
            await page.goto('https://www.kalamullah.com/books.html', timeout=60000)
            
            # Wait for Cloudflare challenge to pass (if any)
            print("Waiting for page to fully load...")
            await asyncio.sleep(10)  # Give time for any challenges
            await page.wait_for_load_state('networkidle', timeout=30000)
            
            title = await page.title()
            print(f"Page Title: {title}")
            
            # Get all links
            links = await page.query_selector_all('a[href]')
            print(f"Total links found: {len(links)}")
            
            # Find PDF links
            pdf_links = []
            all_hrefs = []
            for link in links:
                href = await link.get_attribute('href')
                if href:
                    all_hrefs.append(href)
                    if '.pdf' in href.lower():
                        pdf_links.append(href)
            
            print(f"\nPDF links found: {len(pdf_links)}")
            for pdf in pdf_links[:10]:
                print(f"  {pdf}")
            
            # Find category/sub-page links
            internal_links = [h for h in all_hrefs if h.endswith('.html') and not h.startswith('http')]
            print(f"\nInternal .html links: {len(internal_links)}")
            unique_internal = list(set(internal_links))
            unique_internal.sort()
            for link in unique_internal[:30]:
                print(f"  {link}")
            
            # Save the page content for analysis
            content = await page.content()
            with open('books_page.html', 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"\nSaved page content to books_page.html ({len(content)} chars)")
            
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
            # Try to get page content even on error
            content = await page.content()
            print(f"Page content length: {len(content)}")
            with open('error_page.html', 'w', encoding='utf-8') as f:
                f.write(content)
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_access())
