import asyncio
import sys
import os
from playwright.async_api import async_playwright

# Import the correct exceptions for clearer error handling
from playwright.async_api import Error as PlaywrightError

from bs4 import BeautifulSoup

# --- CDP Connection & On-Demand Extraction ---


async def get_article_text(url):
    """
    Connects to a running Chrome instance via CDP, navigates to the URL 
    in a new tab, and waits for manual activation to extract the content.
    """

    cdp_url = "http://127.0.0.1:9222"
    page = None  # Initialize page to None for cleanup

    print(f"\n{'='*70}")
    print("CHROME CDP MANUAL ACTIVATION SCRAPER")
    print(f"{'='*70}")
    print(f"1. Attempting to connect to running Chrome instance at: {cdp_url}")
    print(f"2. Target URL for extraction: {url}")
    print("3. Press ENTER when you are ready to extract the fully loaded page.")
    print(f"{'='*70}\n")

    async with async_playwright() as p:
        try:
            # 1. Connect to the running browser launched with --remote-debugging-port=9222
            browser = await p.chromium.connect_over_cdp(cdp_url)
            if browser.contexts and browser.contexts[0].pages:
                # Use the first available page in the default context
                page = browser.contexts[0].pages[0]
            else:
                # If connecting directly via CDP, we need a new context and page
                context = await browser.new_context()
                page = await context.new_page()

            print(
                f"✓ Connected to Chrome. Target URL: {page.url if page.url else 'New/Default Tab'}")

            # Playwright must navigate the connected tab to the desired URL.
            print(f"Navigating connected tab to: {url}")
            await page.goto(url, timeout=60000)

            print("\nCheck the Chrome window now.")
            print(
                "Please ensure the article is fully visible and the Cloudflare challenge is solved.")

            # Wait for user input to trigger extraction
            await asyncio.get_event_loop().run_in_executor(
                None,
                input,
                "Press ENTER to extract content from the current page: "
            )

            print("\nExtracting content...")
            # Fetch the final HTML content after manual confirmation
            content = await page.content()

            # Take screenshot for verification
            screenshot_path = 'manual_cdp_screenshot.png'
            print("Taking screenshot...")
            await page.screenshot(path=screenshot_path, full_page=True)
            print(f"✓ Screenshot saved to '{screenshot_path}'")

        except PlaywrightError as e:
            # Catch Playwright-specific errors (like connection timeouts)
            print(f"\n✗ Error connecting or navigating. Check if Chrome is running with the '--remote-debugging-port=9222' flag.")
            print(f"Details: {e}")
            return []
        except Exception as e:
            # Catch other general exceptions
            print(f"\n✗ An unexpected error occurred.")
            print(f"Details: {e}")
            return []
        finally:
            # IMPORTANT: Clean up the connection if a new page was created.
            # We don't close the browser itself (which would close the user's Chrome).
            if page:
                try:
                    pass
                except Exception:
                    pass
            # The 'with async_playwright() as p:' block handles the main cleanup.

    print("\nParsing HTML...")
    soup = BeautifulSoup(content, 'html.parser')

    # Save HTML for debugging
    html_path = 'manual_cdp_content.html'
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(soup.prettify())
    print(f"✓ HTML saved to '{html_path}'")

    main_content = soup.select_one('div.entry-content')

    # Fallback to general article content selectors
    if not main_content:
        print("\nTrying alternative selectors...")
        main_content = soup.select_one('article')
    if not main_content:
        main_content = soup.select_one('main')

    if not main_content:
        print("\n✗ ERROR: Could not find content container (div.entry-content, article, or main)")

        # Simple Cloudflare check for troubleshooting
        page_text = soup.get_text()
        if 'verifying' in page_text.lower() or 'cloudflare' in page_text.lower():
            print("\n⚠ Cloudflare message detected in the raw HTML. Extraction failed.")

        return []

    # Extract all text elements from the main content container
    elements = main_content.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])

    article_text = []
    for elem in elements:
        text = elem.get_text(strip=True)
        # Filter out very short text (e.g., footers, single words) and noise
        if text and len(text) > 20:
            article_text.append(text)

    return article_text


async def main():
    # Attempt to get URL from command line argument
    if len(sys.argv) > 1:
        target_url = sys.argv[1]
    else:
        # Fallback to user input with a reminder
        target_url = input(
            "Enter the URL of the page you are currently viewing in Chrome: ")

    if not target_url.startswith(('http://', 'https://')):
        print("\nError: Please provide a valid URL including 'http://' or 'https://'.")
        return

    extracted_lines = await get_article_text(target_url)

    if extracted_lines:
        print("\n" + "="*70)
        print(f"SUCCESS! EXTRACTED {len(extracted_lines)} PARAGRAPHS")
        print("="*70)

        # Display all content
        output_data = [f"Extracted from: {target_url}\n",
                       f"Total paragraphs: {len(extracted_lines)}\n", "="*70 + "\n"]
        for i, line in enumerate(extracted_lines, 1):
            print(f"\n[{i}] {line}")
            output_data.append(f"[{i}] {line}\n\n")

        # Save to text file
        output_file = 'extracted_article.txt'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("".join(output_data))

        print("\n" + "="*70)
        print(f"✓ Full content saved to '{output_file}'")
        print("="*70)

    else:
        print("FAILED TO EXTRACT CONTENT")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nScript interrupted by user. Exiting.")
