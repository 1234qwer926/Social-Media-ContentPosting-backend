from playwright.async_api import async_playwright
import asyncio
import datetime
import json
import os
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()

X_USERNAME = os.getenv("X_USERNAME")
X_PASSWORD = os.getenv("X_PASSWORD")
COOKIES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "twitter_cookies.json")


async def login_and_save_cookies(page) -> bool:
    """Perform Twitter username/password login via Playwright UI and save session cookies."""
    print("Navigating to Twitter login page...")
    await page.goto("https://x.com/i/flow/login", wait_until="domcontentloaded", timeout=60000)
    await asyncio.sleep(3)

    # Enter username
    try:
        # Wait for the modal input to appear
        input_sel = 'input[autocomplete="username"], input[name="text"]'
        await page.wait_for_selector(input_sel, timeout=20000)
        await page.fill(input_sel, X_USERNAME)
        # Click the 'Next' button specifically instead of just pressing Enter, it's more reliable
        next_btn = await page.wait_for_selector('button:has-text("Next"), div[role="button"]:has-text("Next")', timeout=5000)
        await next_btn.click()
        await asyncio.sleep(4)
    except Exception as e:
        print(f"Username step failed: {e}")
        await page.screenshot(path="login_error_usr.png")
        return False

    # Handle possible "phone/email" verification prompt
    try:
        unusual_input = await page.query_selector('input[data-testid="ocfEnterTextTextInput"]')
        if unusual_input:
            print("Phone/email verification prompt detected, entering username again...")
            await unusual_input.fill(X_USERNAME)
            await page.keyboard.press("Enter")
            await asyncio.sleep(2)
    except Exception:
        pass

    # Enter password
    try:
        await page.wait_for_selector('input[name="password"]', timeout=15000)
        await page.fill('input[name="password"]', X_PASSWORD)
        await page.keyboard.press("Enter")
        await asyncio.sleep(4)
    except Exception as e:
        print(f"Password step failed: {e}")
        await page.screenshot(path="login_error.png")
        return False

    # Verify login success by checking for home timeline
    try:
        await page.wait_for_url(lambda url: "x.com/home" in url or "twitter.com/home" in url, timeout=15000)
        print("Login successful!")
    except Exception:
        title = await page.title()
        print(f"Login result: page title = {title}")
        if "Home" not in title and "home" not in page.url:
            print("Login may have failed.")
            return False

    # Save cookies
    cookies = await page.context.cookies()
    with open(COOKIES_FILE, "w") as f:
        json.dump(cookies, f)
    print(f"Cookies saved to {COOKIES_FILE}")
    return True


async def scrape_twitter_user(username: str = "BRICSinfo", time_window_minutes: int = 30) -> List[Dict]:
    """Scrapes tweets using Playwright — logs in with credentials on first run, reuses cookies after."""
    cutoff_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=time_window_minutes)
    posts = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        page = await context.new_page()

        # Load cached cookies if they exist
        if os.path.exists(COOKIES_FILE):
            print("Loading cached cookies...")
            with open(COOKIES_FILE) as f:
                cookies = json.load(f)
            await context.add_cookies(cookies)
        else:
            print("No cookies found. Forcing login...")
            login_ok = await login_and_save_cookies(page)
            if not login_ok:
                await browser.close()
                return []

        # Navigate to the target profile
        profile_url = f"https://x.com/{username}"
        print(f"Navigating to {profile_url}...")
        await page.goto(profile_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(3)

        # Confirm we are logged in (not seeing the public view)
        content = await page.content()
        page_title = await page.title()
        if "Log in" in content[:2000] or "Sign in" in page_title or "login" in page.url:
            print("Still seeing login wall — cookies may have expired. Re-logging in...")
            login_ok = await login_and_save_cookies(page)
            if not login_ok:
                await browser.close()
                return []
            await page.goto(profile_url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(3)

        # Wait for tweets to load
        try:
            await page.wait_for_selector('article[data-testid="tweet"]', timeout=20000)
            print("Tweets loaded!")
        except Exception:
            print("Tweets did not appear — page may not be authenticated or selector changed.")
            print(f"Page title: {await page.title()}, URL: {page.url}")
            await browser.close()
            return []

        # Scroll to load more tweets
        await page.evaluate("window.scrollBy(0, 1000)")
        await asyncio.sleep(2)

        articles = await page.query_selector_all('article[data-testid="tweet"]')
        print(f"Found {len(articles)} tweet articles")

        for article in articles:
            try:
                # Time
                time_el = await article.query_selector("time")
                if not time_el:
                    print("  -> Skipped: No <time> element")
                    continue
                dt_str = await time_el.get_attribute("datetime")
                if not dt_str:
                    print("  -> Skipped: <time> has no datetime attribute")
                    continue
                created_at = datetime.datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                if created_at < cutoff_time:
                    print(f"  -> Skipped: Too old ({created_at} < {cutoff_time})")
                    continue

                # Text
                text_el = await article.query_selector('div[data-testid="tweetText"]')
                text_content = (await text_el.inner_text()) if text_el else ""
                
                print(f"  -> Extracted text: {text_content[:30]!r}")
                print(f"  -> Extracted time: {created_at} vs Cutoff: {cutoff_time}")

                if created_at < cutoff_time:
                    print("  -> Discarded: older than cutoff")
                    continue

                if not text_content or text_content.startswith("RT @"):
                    print("  -> Discarded: empty or RT")
                    continue

                # Tweet ID
                tweet_id = ""
                for link in await article.query_selector_all('a[href*="/status/"]'):
                    href = await link.get_attribute("href")
                    if href and "/status/" in href:
                        tweet_id = href.split("/status/")[-1].split("?")[0]
                        break
                if not tweet_id:
                    continue

                # Citations (external URLs from card or links)
                citations = []
                for link in await article.query_selector_all("a[href]"):
                    href = (await link.get_attribute("href")) or ""
                    if href.startswith("http") and "x.com" not in href and "twitter.com" not in href and href not in citations:
                        citations.append(href)

                # Inline image
                inline_image = ""
                img_el = await article.query_selector('img[src*="pbs.twimg.com/media"]')
                if img_el:
                    src = (await img_el.get_attribute("src")) or ""
                    if src:
                        inline_image = src.split("?")[0] + "?format=jpg&name=large"

                posts.append({
                    "tweet_id": tweet_id,
                    "text_content": text_content,
                    "created_at": created_at,
                    "author": username,
                    "citations": citations,
                    "inline_image": inline_image,
                })
                print(f"  [{created_at}] {text_content[:70]}...")

            except Exception as e:
                print(f"Error parsing article: {e}")
                continue

        await browser.close()

    print(f"Total posts in last {time_window_minutes}min: {len(posts)}")
    return posts
