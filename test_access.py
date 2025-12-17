import cloudscraper
from bs4 import BeautifulSoup

cookies = {
    '__qca': 'P1-18fa7836-5d2c-47ad-9d07-a40f5fb77386',
    'cf_clearance': 'LPAsw6vhfYi8eMzUmJ3cGQSkFLD4Him5z6Eg8fmTOxk-1765820814-1.2.1.1-n91UXa0loVdmvkRA7WmIBJElQaP8fchR.usNtWtI2Wl0STT_Pd_pq7Sn.CaFA9P5TPmlp1mz46HrczO.rILOMxw28eFPl39u2cIqhLmfgHvoOnuQ7t493RApsOvjHH4a13MeVxy6rJJmwLTw3LStPqYoXnFxyUznqsnD82XmAHQlnRYStZK.e7SKk7XdbB.AuqOwXC.juAzhLUCE_eSbkTJJz7O4mLvzGtRFdJIOAzQ'
}

scraper = cloudscraper.create_scraper()

# Add the cookies
for name, value in cookies.items():
    scraper.cookies.set(name, value)

response = scraper.get('https://www.kalamullah.com/books.html')
print(f'Status: {response.status_code}')
print(f'Length: {len(response.text)}')

if response.status_code == 200:
    soup = BeautifulSoup(response.text, 'lxml')
    title = soup.title.string if soup.title else "No title"
    print(f'Title: {title}')
    
    # Find all links
    links = soup.find_all('a', href=True)
    print(f'Total links: {len(links)}')
    
    # Show first 30 links
    print("\nFirst 30 links:")
    for link in links[:30]:
        href = link.get('href')
        text = link.get_text(strip=True)[:50] if link.get_text(strip=True) else ""
        print(f'  {href} -> {text}')
    
    # Find PDF links
    pdf_links = [link.get('href') for link in links if '.pdf' in link.get('href', '').lower()]
    print(f'\nPDF links found: {len(pdf_links)}')
    for pdf in pdf_links[:10]:
        print(f'  {pdf}')
else:
    print(f'Failed with status {response.status_code}')
    print(response.text[:2000])
