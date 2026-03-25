import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import os
import asyncio
from typing import List, Dict, Optional

async def get_file_metadata(client: httpx.AsyncClient, url: str, base_url: str) -> Optional[Dict]:
    """Check a URL for size and return metadata if it matches."""
    try:
        response = await client.head(url, follow_redirects=True, timeout=10.0)
        if response.status_code != 200:
            response = await client.get(url, follow_redirects=True, timeout=10.0, headers={"Range": "bytes=0-0"})

        content_length = response.headers.get("Content-Length")
        size_bytes = int(content_length) if content_length else 0
        
        filename = os.path.basename(urlparse(url).path)
        if not filename:
            filename = "download"
            
        return {
            "url": url,
            "filename": filename,
            "size_bytes": size_bytes,
            "size_mb": round(size_bytes / (1024 * 1024), 2) if size_bytes else 0,
            "content_type": response.headers.get("Content-Type", "unknown")
        }
    except Exception as e:
        print(f"Error checking {url}: {e}")
        return None

async def scrape_url(url: str, extensions: List[str], max_size_mb: float = 100.0, scan_subpages: bool = False, min_size_mb: float = 0.0, exclude_patterns: List[str] = None, limit: int = 500, include_patterns: List[str] = None) -> List[Dict]:
    """Scrape a URL for specific file types and filter by size, exclusions, and inclusions."""
    async with httpx.AsyncClient(follow_redirects=True, verify=False) as client:
        try:
            response = await client.get(url, timeout=30.0)
            response.raise_for_status()
        except Exception as e:
            print(f"Failed to fetch {url}: {e}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")
        domain = urlparse(url).netloc
        
        all_links = set()
        subpage_links = set()
        
        for a in soup.find_all("a", href=True):
            full_url = urljoin(url, a["href"])
            all_links.add(full_url)
            if scan_subpages and urlparse(full_url).netloc == domain:
                if not any(x in full_url.lower() for x in ["/contact", "/about", "/gallery", "/login", "/wp-admin"]):
                    subpage_links.add(full_url)
            
        for img in soup.find_all("img", src=True):
            all_links.add(urljoin(url, img["src"]))
            
        for source in soup.find_all("source", src=True):
            all_links.add(urljoin(url, source["src"]))

        if scan_subpages and subpage_links:
            print(f"Deep scanning {min(len(subpage_links), 15)} subpages...")
            for sub_url in list(subpage_links)[:15]:
                try:
                    sub_resp = await client.get(sub_url, timeout=10.0)
                    if sub_resp.status_code == 200:
                        sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                        for a in sub_soup.find_all("a", href=True):
                            all_links.add(urljoin(sub_url, a["href"]))
                except:
                    continue

        target_links = []
        for link in all_links:
            path = urlparse(link).path.lower()
            filename = os.path.basename(path)
            
            # 1. Check Extensions
            matching_ext = any(path.endswith(ext.lower() if ext.startswith(".") else f".{ext.lower()}") for ext in extensions)
            
            if matching_ext:
                # 2. Check Exclusions
                is_excluded = False
                if exclude_patterns:
                    for pattern in exclude_patterns:
                        if pattern.strip() and pattern.strip().lower() in filename:
                            is_excluded = True
                            break
                
                if is_excluded:
                    continue
                    
                # 3. Check Inclusions (if any provide, must match at least one)
                is_included = True
                if include_patterns:
                    is_included = False
                    for pattern in include_patterns:
                        if pattern.strip() and pattern.strip().lower() in filename:
                            is_included = True
                            break
                
                if is_included:
                    target_links.append(link)

        results = []
        tasks = [get_file_metadata(client, link, url) for link in target_links[:limit]]
        metadata_list = await asyncio.gather(*tasks)
        
        for meta in metadata_list:
            if meta:
                if (meta["size_mb"] >= min_size_mb and meta["size_mb"] <= max_size_mb) or meta["size_bytes"] == 0:
                    results.append(meta)
                    
        return results
