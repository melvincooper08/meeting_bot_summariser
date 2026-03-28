# platforms/teams.py
import asyncio
import re

async def join_teams(page, meeting_url: str, bot_name: str):
    print(f"[TEAMS] Navigating to: {meeting_url}", flush=True)
    await page.goto(meeting_url, wait_until="domcontentloaded")
    await asyncio.sleep(4)

    try:
        print(f"[TEAMS] Page title: {await page.title()}", flush=True)
    except:
        print("[TEAMS] Page title unavailable (navigation in progress)", flush=True)

    # --- Step A: Choose to join on the web ---
    web_selectors = [
        'text="Join on the web instead"',
        'text="Continue on this browser"',
        'a:has-text("Join on the web")',
        'button:has-text("Join on the web")',
    ]
    for sel in web_selectors:
        try:
            btn = page.locator(sel).first
            if await btn.is_visible(timeout=3000):
                print(f"[TEAMS] Clicking 'join on web' via: {sel}", flush=True)
                await btn.click()
                await asyncio.sleep(2)
                break
        except:
            continue

    # --- Step B: Fill in name ---
    name_selectors = [
        '[placeholder="Type your name"]',
        '[data-tid="prejoin-display-name-input"]',
        'input[type="text"]',
    ]
    name_filled = False
    for sel in name_selectors:
        try:
            inp = page.locator(sel).first
            await inp.wait_for(state="visible", timeout=8000)
            await inp.fill(bot_name)
            print(f"[TEAMS] Filled name '{bot_name}' via: {sel}", flush=True)
            name_filled = True
            await asyncio.sleep(0.5)
            break
        except:
            continue

    if not name_filled:
        print("[TEAMS] WARNING: Could not fill name input", flush=True)

    # --- Step C: Disable camera and mic ---
    for tid in ["toggle-video", "toggle-mute"]:
        try:
            await page.click(f'[data-tid="{tid}"]', timeout=2000)
            print(f"[TEAMS] Clicked {tid}", flush=True)
        except:
            pass

    # --- Step D: Click Join ---
    join_selectors = [
        '[data-tid="prejoin-join-button"]',
        'button:has-text("Join now")',
        'button:has-text("Join")',
    ]

    joined = False
    for attempt in range(20):
        print(f"[TEAMS] Join attempt {attempt + 1}...", flush=True)
        for sel in join_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    print(f"[TEAMS] Clicked join via: {sel}", flush=True)
                    joined = True
                    break
            except:
                continue
        if joined:
            break
        await asyncio.sleep(3)

    if not joined:
        raise Exception("Could not find or click the Join button after 60 seconds")

    # --- Step E: Wait for lobby or meeting ---
    print("[TEAMS] Waiting for lobby or meeting admission...", flush=True)

    lobby_texts = [
        "Someone in the meeting should let you in soon",
        "Waiting for the host to admit you",
        "waiting to be admitted",
        "You're in the lobby",
        "in the virtual lobby",
    ]

    meeting_signs = [
        '[data-tid="calling-roster-button"]',
        '[data-tid="meeting-composite"]',
        '[data-tid="call-leave-button"]',
        '[data-tid="hangup-button"]',
        'button[aria-label*="Leave"]',
        'button[aria-label*="leave"]',
        '[class*="calling-unified-bar"]',
        '[id*="hangup"]',
    ]

    in_lobby   = False
    in_meeting = False
    loop_time  = asyncio.get_event_loop().time
    deadline   = loop_time() + 600  # 10 min — host may be slow to admit
    dump_count = 0

    while loop_time() < deadline:
        # ── Lobby check ───────────────────────────────────────────────
        for text in lobby_texts:
            try:
                if await page.locator(f'text="{text}"').is_visible(timeout=500):
                    if not in_lobby:
                        print(f"[TEAMS] Bot is in the lobby: '{text}'", flush=True)
                        in_lobby = True
                    break
            except:
                pass

        # ── Meeting check ─────────────────────────────────────────────
        for sel in meeting_signs:
            try:
                if await page.locator(sel).is_visible(timeout=500):
                    print(f"[TEAMS] Bot is now in the meeting (selector: {sel})", flush=True)
                    in_meeting = True
                    break
            except:
                pass

        if in_meeting:
            break

        # ── Debug dump every ~15 seconds ─────────────────────────────
        dump_count += 1
        if dump_count % 5 == 0:
            ts = int(loop_time())
            try:
                shot_path = f"/app/audio_recordings/teams-waiting-{ts}.png"
                await page.screenshot(path=shot_path, full_page=True)
                print(f"[TEAMS] Screenshot: {shot_path}", flush=True)
            except Exception as e:
                print(f"[TEAMS] Screenshot failed: {e}", flush=True)

            try:
                html = await page.content()
                html_path = f"/app/audio_recordings/teams-page-{ts}.html"
                with open(html_path, "w") as f:
                    f.write(html)
                print(f"[TEAMS] HTML dump: {html_path}", flush=True)

                tids = sorted(set(re.findall(r'data-tid="([^"]+)"', html)))
                print(f"[TEAMS] data-tid values present: {tids}", flush=True)

                labels = re.findall(r'aria-label="([^"]+)"', html)
                relevant = [l for l in labels if any(
                    kw in l.lower() for kw in ["leave", "roster", "hang", "end", "admit", "call"]
                )]
                if relevant:
                    print(f"[TEAMS] Relevant aria-labels: {relevant}", flush=True)
            except Exception as e:
                print(f"[TEAMS] HTML dump failed: {e}", flush=True)

        print("[TEAMS] Still waiting for admission...", flush=True)
        await asyncio.sleep(3)

    if not in_meeting:
        await page.screenshot(
            path="/app/audio_recordings/teams-join-timeout.png",
            full_page=True
        )
        raise Exception("Timed out waiting for Teams admission after 10 minutes")

    print("[TEAMS] Bot is inside the Teams call.", flush=True)


async def check_teams_ended(page) -> bool:
    end_indicators = [
        '[data-tid="call-ended"]',
        'text="The call has ended"',
        'text="You left the meeting"',
        'text="This meeting has ended"',
    ]
    for selector in end_indicators:
        try:
            if await page.locator(selector).is_visible(timeout=1000):
                print(f"[TEAMS] End detected: {selector}", flush=True)
                return True
        except:
            continue
    return False