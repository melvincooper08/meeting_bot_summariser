# platforms/zoom.py
import asyncio

async def join_zoom(page, meeting_url: str, bot_name: str, password: str = None):
    """
    Joins Zoom via their web client (zoom.us/wc/join/).
    Does not require the Zoom desktop app.
    """

    # Convert standard Zoom URL to web client URL
    # https://zoom.us/j/123456789 → https://zoom.us/wc/join/123456789
    import re
    match = re.search(r'zoom\.us/j/(\d+)', meeting_url)
    if match:
        meeting_id = match.group(1)
        web_url = f"https://zoom.us/wc/join/{meeting_id}"
        if password:
            web_url += f"?pwd={password}"
    else:
        web_url = meeting_url

    print(f"Joining Zoom via web client: {web_url}")
    await page.goto(web_url, wait_until="networkidle")
    await asyncio.sleep(3)

    # --- Step A: Accept cookies if prompted ---
    try:
        await page.click('button:has-text("Accept")', timeout=3000)
    except:
        pass

    # --- Step B: Fill in bot name ---
    try:
        name_input = page.locator('#input-for-name, [placeholder="Your Name"]')
        await name_input.wait_for(timeout=8000)
        await name_input.fill(bot_name)
    except:
        print("Could not find name input")

    # --- Step C: Click Join ---
    join_selectors = [
        'button.preview-join-button',
        'button:has-text("Join")',
        '[data-testid="prejoin-join-btn"]',
    ]
    for selector in join_selectors:
        try:
            if await page.locator(selector).is_visible(timeout=2000):
                await page.locator(selector).click()
                break
        except:
            continue

    await asyncio.sleep(3)

    # --- Step D: Handle audio prompt ---
    # Zoom asks "Join with computer audio" — we need to click this
    try:
        audio_btn = page.locator(
            'button:has-text("Join with Computer Audio"), '
            'button:has-text("Join Audio by Computer")'
        )
        if await audio_btn.is_visible(timeout=5000):
            await audio_btn.click()
    except:
        pass

    # --- Step E: Mute mic immediately ---
    try:
        mute_btn = page.locator('[aria-label="Mute"], button.join-audio-by-voip__join-btn')
        if await mute_btn.is_visible(timeout=3000):
            await mute_btn.click()
    except:
        pass

    # --- Step F: Wait until inside ---
    await page.wait_for_selector(
        '.meeting-client-inner, #wc-container-right',
        timeout=60000
    )
    print("Bot is inside the Zoom call")

async def check_zoom_ended(page) -> bool:
    indicators = [
        '.meeting-ended-dialog',
        'text="This meeting has been ended"',
        'text="The meeting has been ended by the host"',
    ]
    for indicator in indicators:
        try:
            if await page.locator(indicator).is_visible(timeout=1000):
                return True
        except:
            continue
    return False