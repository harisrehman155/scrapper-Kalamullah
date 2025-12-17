"""Simple test to check if collection sections are detected properly"""
from bs4 import BeautifulSoup

html = """
<td id="attributes" bgcolor="#FFFFFF"> 
<h2 class="sidetitle">Islamic Creed Series </h2><br>
<p align="center"><b>Author: Dr Umar S al-Ashqar | Volumes: 8 | Size: 14 MB</b></p>
<ul>
<li><a href="belief-in-allah.html">Belief in Allah</a></li>
<li><a href="day-of-resurrection.html">The Day of Resurrection</a></li>
</ul>
</td>
"""

soup = BeautifulSoup(html, 'lxml')
section = soup.find('td', id='attributes')

if section:
    print("Found section!")
    
    # Check for h2
    h2 = section.find('h2', class_='sidetitle')
    if h2:
        print(f"Collection name: {h2.get_text(strip=True)}")
    
    # Check for lis
    lis = section.find_all('li')
    print(f"Found {len(lis)} list items")
    
    for li in lis:
        link = li.find('a', href=True)
        if link:
            print(f"  - {link.get_text(strip=True)} -> {link['href']}")
else:
    print("Section not found!")
