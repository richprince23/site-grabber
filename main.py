import sys
import os
import argparse

# Add local libs to path if they exist
local_libs = "/tmp/site-grabber-libs"
if os.path.exists(local_libs):
    sys.path.insert(0, local_libs)

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from urllib.parse import urlparse
import uvicorn
import httpx
import asyncio
from typing import List, Optional
import io
import zipfile
from scraper import scrape_url

app = FastAPI(title="Site Grabber")
templates = Jinja2Templates(directory="templates")

import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback
    error_msg = f"Unhandled exception: {str(exc)}"
    logger.error(f"{error_msg}\n{traceback.format_exc()}")
    return HTMLResponse(content=f"<html><body><h1>Internal Server Error</h1><pre>{error_msg}</pre></body></html>", status_code=500)

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    try:
        logger.info("Serving index page")
        response = templates.TemplateResponse(request=request, name="index.html")
        return response
    except Exception as e:
        import traceback
        logger.error(f"Template rendering error: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Render Error: {str(e)}")

class ScrapeRequest(BaseModel):
    url: str
    extensions: str
    max_size_mb: float = 100.0
    min_size_mb: float = 0.0
    scan_subpages: bool = False
    exclude_patterns: str = ""
    include_patterns: str = ""
    limit: int = 500

class DownloadRequest(BaseModel):
    urls: List[str]

@app.post("/api/scrape")
async def api_scrape(request: ScrapeRequest):
    try:
        ext_list = [e.strip() for e in request.extensions.split(",") if e.strip()]
        exclude_list = [e.strip() for e in request.exclude_patterns.split(",") if e.strip()]
        include_list = [e.strip() for e in request.include_patterns.split(",") if e.strip()]
        
        if not ext_list:
            raise HTTPException(status_code=400, detail="No extensions provided")
        
        results = await scrape_url(
            request.url, 
            ext_list, 
            request.max_size_mb, 
            request.scan_subpages, 
            request.min_size_mb,
            exclude_list,
            request.limit,
            include_list
        )
        return {"results": results}
    except Exception as e:
        logger.error(f"Scrape error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/download-zip")
async def download_zip(request: DownloadRequest):
    if not request.urls:
        raise HTTPException(status_code=400, detail="No URLs provided")

    zip_buffer = io.BytesIO()
    try:
        async with httpx.AsyncClient(verify=False, follow_redirects=True) as client:
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                for url in request.urls:
                    try:
                        response = await client.get(url, timeout=30.0)
                        if response.status_code == 200:
                            filename = os.path.basename(urlparse(url).path) or "file"
                            zip_file.writestr(filename, response.content)
                    except Exception as e:
                        logger.warning(f"Failed to download {url} for zip: {e}")

        zip_buffer.seek(0)
        return StreamingResponse(
            zip_buffer, 
            media_type="application/x-zip-compressed",
            headers={"Content-Disposition": "attachment; filename=grabber_files.zip"}
        )
    except Exception as e:
        logger.error(f"ZIP creation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Site Grabber server.")
    parser.add_argument("--port", type=int, help="Port to run the server on")
    args = parser.parse_args()

    # Priority: Command line argument > Environment variable > Default (8000)
    port = args.port or int(os.environ.get("PORT", 8000))
    
    uvicorn.run(app, host="0.0.0.0", port=port)
