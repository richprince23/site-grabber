import asyncio
import sys
import os

# Add local libs to path if they exist
local_libs = "/tmp/site-grabber-libs"
if os.path.exists(local_libs):
    sys.path.insert(0, local_libs)

from scraper import scrape_url

async def test():
    url = "https://curriculumresources.edu.gh/year1/"
    extensions = ["pdf"]
    print(f"Scraping {url} for {extensions}...")
    results = await scrape_url(url, extensions)
    print(f"Found {len(results)} files:")
    for res in results:
        print(f"- {res['filename']} ({res['size_mb']} MB)")

if __name__ == "__main__":
    asyncio.run(test())
