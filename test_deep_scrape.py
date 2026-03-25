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
    print(f"Deep Scraping {url} for {extensions}...")
    results = await scrape_url(url, extensions, scan_subpages=True)
    print(f"Found {len(results)} files:")
    for res in results[:10]:  # Show first 10
        print(f"- {res['filename']} ({res['size_mb']} MB)")
    if len(results) > 10:
        print(f"... and {len(results) - 10} more")

if __name__ == "__main__":
    asyncio.run(test())
