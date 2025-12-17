"""Test Playwright with user's Chrome profile to bypass Cloudflare"""
import asyncio
import os
from playwright.async_api import async_playwright

async def test_with_profile():
    async with async_playwright() as p:
        # Get user's Chrome profile path
        user_data_dir = os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\User Data')
        
        print(f"Using Chrome profile at: {user_data_dir}")
        
        # Launch Chrome with user's existing profile
        # This should have the cookies already set
        context = await p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            channel='chrome',  # Use installed Chrome
            headless=False,  # Need to be visible for Cloudflare
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        print("Navigating to kalamullah.com/books.html...")
        try:
            await page.goto('https://www.kalamullah.com/books.html', timeout=60000)
            
            # Wait for page to load
            print("Waiting for page content...")
            await asyncio.sleep(5)
            await page.wait_for_load_state('networkidle', timeout=60000)
            
            title = await page.title()
            print(f"Page Title: {title}")
            
            # Check if we passed Cloudflare
            if 'Just a moment' in title:
                print("Still on Cloudflare challenge page. Waiting longer...")
                await asyncio.sleep(15)
                title = await page.title()
                print(f"New Page Title: {title}")
            
            # Get all links
            links = await page.query_selector_all('a[href]')
            print(f"Total links found: {len(links)}")
            
            # Find PDF links and internal links
            pdf_links = []
            internal_links = []
            for link in links:
                href = await link.get_attribute('href')
                if href:
                    if '.pdf' in href.lower():
                        pdf_links.append(href)
                    elif href.endswith('.html') and not href.startswith('http'):
                        internal_links.append(href)
            
            print(f"\nPDF links found: {len(pdf_links)}")
            for pdf in pdf_links[:10]:
                print(f"  {pdf}")
            
            print(f"\nInternal .html links: {len(set(internal_links))}")
            for link in sorted(set(internal_links))[:30]:
                print(f"  {link}")
            
            # Save the page content
            content = await page.content()
            with open('books_page.html', 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"\nSaved page content to books_page.html ({len(content)} chars)")
            
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
        
        await context.close()

if __name__ == "__main__":
    asyncio.run(test_with_profile())
