import httpx
from bs4 import BeautifulSoup

async def extract_image_from_url(url: str) -> str:
    """Attempts to fetch the primary og:image from a given URL."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, follow_redirects=True)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                meta_og_image = soup.find('meta', property='og:image')
                if meta_og_image and meta_og_image.get('content'):
                    return meta_og_image['content']
    except Exception as e:
        print(f"Error extracting image from {url}: {e}")
    return None
