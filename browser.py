# browser.py
from playwright.async_api import async_playwright
import asyncio

async def launch_browser():
    """
    Launches Chromium with all the flags needed to:
    - Run without a real display (using Xvfb)
    - Accept mic/camera permissions automatically
    - Not be detected as a bot
    - Play audio to the virtual speaker
    """
    playwright = await async_playwright().start()

    browser = await playwright.chromium.launch(
        headless=False,  # IMPORTANT: must be False for WebRTC (audio) to work
        args=[
            # Security — needed for running as root in Docker
            "--no-sandbox",
            "--disable-setuid-sandbox",

            # Memory — Chrome uses a shared memory filesystem
            "--disable-dev-shm-usage",
            "--shm-size=1gb",

            # Audio — auto-accept mic permissions, use virtual devices
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--allow-file-access-from-files",

            # Autoplay — allow audio to play without user gesture
            "--autoplay-policy=no-user-gesture-required",

            # Display — point at our Xvfb virtual display
            "--display=:99",

            # Performance — reduce unnecessary rendering
            "--disable-gpu",
            "--disable-software-rasterizer",

            # Anti-detection — make Chrome look less like a bot
            "--disable-blink-features=AutomationControlled",

            # Window size
            "--window-size=1280,720",
        ]
    )

    # Create a browser context with permissions pre-granted
    context = await browser.new_context(
        permissions=["microphone", "camera", "notifications"],
        # Pretend to be a regular Chrome user
        user_agent=(
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        viewport={"width": 1280, "height": 720},
    )

    page = await context.new_page()

    # Remove the webdriver flag that websites use to detect automation
    await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
    """)

    return browser, context, page