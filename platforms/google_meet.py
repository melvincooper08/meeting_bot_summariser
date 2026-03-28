# platforms/google_meet.py
import asyncio

async def join_google_meet(page, meeting_url: str, bot_name: str):
    """
    Joins a Google Meet call as a guest.
    No Google account needed.
    """
    print(f"Navigating to {meeting_url}")
    await page.goto(meeting_url, wait_until="networkidle")
    await asyncio.sleep(3)

    # --- Step A: Dismiss sign-in prompt if it appears ---
    try:
        # Sometimes Google asks you to sign in — we want to join as guest
        guest_btn = page.locator('text="Join as guest"')
        if await guest_btn.is_visible(timeout=4000):
            await guest_btn.click()
            await asyncio.sleep(1)
    except:
        pass

    # --- Step B: Type the bot's name ---
    try:
        name_input = page.locator('input[placeholder="Your name"]')
        await name_input.wait_for(timeout=8000)
        await name_input.fill(bot_name)
        await asyncio.sleep(0.5)
    except:
        print("Name input not found — may already be signed in")

    # --- Step C: Turn off mic and camera before joining ---
    # We don't want to broadcast anything
    try:
        # Camera off
        cam_btn = page.locator('[data-is-muted="false"][data-tooltip*="camera"]')
        if await cam_btn.is_visible(timeout=2000):
            await cam_btn.click()
    except:
        pass

    try:
        # Mic off
        mic_btn = page.locator('[data-is-muted="false"][data-tooltip*="microphone"]')
        if await mic_btn.is_visible(timeout=2000):
            await mic_btn.click()
    except:
        pass

    # --- Step D: Click the join button ---
    # Try multiple selectors — Google changes these occasionally
    join_selectors = [
        'button:has-text("Ask to join")',
        'button:has-text("Join now")',
        'button:has-text("Join")',
        '[data-mdc-dialog-action="join"]',
        '[jsname="Qx7uuf"]',   # internal attribute — less stable
    ]

    joined = False
    for selector in join_selectors:
        try:
            btn = page.locator(selector)
            if await btn.is_visible(timeout=2000):
                await btn.click()
                joined = True
                print(f"Clicked join button: {selector}")
                break
        except:
            continue

    if not joined:
        # Take a screenshot so you can debug what the page looks like
        await page.screenshot(path="/debug/meet-join-failed.png")
        raise Exception("Could not find join button on Google Meet")

    # --- Step E: Wait until admitted into the meeting ---
    print("Waiting to be admitted...")
    await page.wait_for_selector(
        # This element appears once you're inside the meeting
        '[data-call-ended="false"], [data-allocation-token]',
        timeout=120000  # wait up to 2 minutes (host might be slow to admit)
    )
    print("Bot is inside the Google Meet call")

async def check_meet_ended(page) -> bool:
    """Returns True if the meeting has ended."""
    indicators = [
        'text="You\'ve left the call"',
        'text="The call has ended"',
        '[data-call-ended="true"]',
    ]
    for indicator in indicators:
        try:
            if await page.locator(indicator).is_visible(timeout=1000):
                return True
        except:
            continue
    return False