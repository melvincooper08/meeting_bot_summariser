# bot.py
import asyncio
import os
import re
import requests
from startup import start_virtual_display, start_virtual_audio
from browser import launch_browser
from recorder import AudioRecorder
from platforms.google_meet import join_google_meet, check_meet_ended
from platforms.zoom import join_zoom, check_zoom_ended
from platforms.teams import join_teams, check_teams_ended

MEETING_URL  = os.environ["MEETING_URL"]
MEETING_ID   = os.environ["MEETING_ID"]
PLATFORM     = os.environ["PLATFORM"]
BOT_NAME     = os.environ.get("BOT_NAME", "Notes Bot")
CALLBACK_URL = os.environ["CALLBACK_URL"]

ALONE_CHECK_GRACE_SECONDS = 60

async def run_bot():
    print(f"[BOT] Starting for meeting {MEETING_ID} on {PLATFORM}", flush=True)

    start_virtual_display()
    start_virtual_audio()

    browser, context, page = await launch_browser()
    recorder = AudioRecorder(MEETING_ID)

    try:
        notify_status("joining")

        if PLATFORM == "meet":
            await join_google_meet(page, MEETING_URL, BOT_NAME)
        elif PLATFORM == "zoom":
            await join_zoom(page, MEETING_URL, BOT_NAME)
        elif PLATFORM == "teams":
            await join_teams(page, MEETING_URL, BOT_NAME)
        else:
            raise Exception(f"Unknown platform: {PLATFORM}")

        recorder.start()
        notify_status("recording")
        print("[BOT] Recording started. Waiting for meeting to end...", flush=True)

        await asyncio.sleep(10)
        participants = await get_participants(page, PLATFORM)
        print(f"[BOT] Initial participants: {participants}", flush=True)
        notify_participants(participants)

        check_ended = {
            "meet":  check_meet_ended,
            "zoom":  check_zoom_ended,
            "teams": check_teams_ended,
        }[PLATFORM]

        joined_at  = asyncio.get_event_loop().time()
        loop_count = 0

        while True:
            loop_count += 1
            print(f"[BOT] Poll #{loop_count} — checking if meeting ended...", flush=True)

            ended = False
            try:
                ended = await asyncio.wait_for(check_ended(page), timeout=10)
            except asyncio.TimeoutError:
                print("[BOT] check_ended timed out — treating as still running", flush=True)

            if ended:
                print("[BOT] Meeting ended — stopping bot", flush=True)
                break

            elapsed = asyncio.get_event_loop().time() - joined_at
            if elapsed >= ALONE_CHECK_GRACE_SECONDS:
                participants = await get_participants(page, PLATFORM)
                print(f"[BOT] Participants: {participants}", flush=True)

                if len(participants) == 1:
                    print("[BOT] Bot is alone — stopping", flush=True)
                    break
                elif len(participants) == 0:
                    print("[BOT] Warning: 0 participants detected (selector failure?), continuing...", flush=True)
                    try:
                        debug_img = f"/app/audio_recordings/{MEETING_ID}-debug-roster.png"
                        debug_html = f"/app/audio_recordings/{MEETING_ID}-debug-roster.html"
                        await page.screenshot(path=debug_img)
                        content = await page.content()
                        import aiofiles
                        async with aiofiles.open(debug_html, mode="w") as f:
                            await f.write(content)
                        print(f"[BOT] Debug files saved: {debug_img}, {debug_html}", flush=True)
                    except Exception as e:
                        print(f"[BOT] Debug save failed: {e}", flush=True)
            else:
                remaining = int(ALONE_CHECK_GRACE_SECONDS - elapsed)
                print(f"[BOT] Skipping alone-check (grace period, {remaining}s remaining)", flush=True)

            await asyncio.sleep(15)

    except Exception as e:
        print(f"[BOT] Error: {e}", flush=True)
        try:
            await page.screenshot(path=f"/app/audio_recordings/{MEETING_ID}-error.png")
        except Exception as ss_err:
            print(f"[BOT] Screenshot failed: {ss_err}", flush=True)
        notify_status("failed", error=str(e))

    finally:
        print("[BOT] Stopping recorder...", flush=True)
        wav_path = recorder.stop()

        print("[BOT] Closing browser...", flush=True)
        try:
            await asyncio.wait_for(browser.close(), timeout=10)
        except Exception as e:
            print(f"[BOT] Browser close error (ignored): {e}", flush=True)

        file_size = recorder.get_file_size_mb()
        print(f"[BOT] Recording size: {file_size:.2f} MB", flush=True)

        if file_size > 0.1:
            notify_done(wav_path)
        else:
            notify_status("failed", error="Recording file is empty or too small")

        print("[BOT] All done — exiting.", flush=True)
        os._exit(0)

# ── Helpers ────────────────────────────────────────────────────────────────

def notify_status(status: str, error: str = None):
    payload = {"meeting_id": MEETING_ID, "status": status}
    if error:
        payload["error"] = error
    try:
        requests.post(f"{CALLBACK_URL}/bot-status", json=payload, timeout=5)
        print(f"[BOT] Status notified: {status}", flush=True)
    except Exception as e:
        print(f"[BOT] notify_status failed (ignored): {e}", flush=True)

def notify_done(wav_path: str):
    try:
        requests.post(f"{CALLBACK_URL}/bot-done", json={
            "meeting_id": MEETING_ID,
            "wav_path":   wav_path,
            "status":     "done"
        }, timeout=5)
        print(f"[BOT] notify_done sent for {wav_path}", flush=True)
    except Exception as e:
        print(f"[BOT] notify_done failed (ignored): {e}", flush=True)

def notify_participants(participants: list):
    try:
        requests.post(f"{CALLBACK_URL}/bot-participants", json={
            "meeting_id":   MEETING_ID,
            "participants": participants
        }, timeout=5)
    except Exception as e:
        print(f"[BOT] notify_participants failed (ignored): {e}", flush=True)

async def get_participants(page, platform: str) -> list:
    participants = []
    try:
        if platform == "meet":
            items = await page.locator('[data-participant-id]').all()
            for item in items:
                name = await item.get_attribute("data-participant-name")
                if name:
                    participants.append(name)

        elif platform == "zoom":
            items = await page.locator('.participants-item__display-name').all()
            for item in items:
                name = await item.inner_text()
                if name:
                    participants.append(name.strip())

        elif platform == "teams":
            # Primary: Teams sets data-tid="<Name>" on each video stream wrapper.
            # Confirmed in debug HTML — works without the roster panel being open.
            stream_els = await page.locator('[data-stream-type="Video"]').all()
            for el in stream_els:
                name = await el.get_attribute("data-tid")
                if name:
                    participants.append(name.strip())

            # Fallback: if cameras are off and no stream elements exist,
            # Teams still sets per-participant CSS classes like "bkg_MelvinMarioCooper"
            if not participants:
                print("[BOT] No stream elements found, trying bkg_ class fallback...", flush=True)
                all_els = await page.locator('[class*="bkg_"]').all()
                seen = set()
                for el in all_els:
                    cls = await el.get_attribute("class") or ""
                    for part in cls.split():
                        if part.startswith("bkg_") and part != "bkg_":
                            raw = part[4:]  # strip "bkg_"
                            name = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', raw)
                            if name and name not in seen:
                                seen.add(name)
                                participants.append(name)

            participants = list(dict.fromkeys(participants))  # deduplicate, preserve order

    except Exception as e:
        print(f"[BOT] get_participants error: {e}", flush=True)

    return participants

if __name__ == "__main__":
    asyncio.run(run_bot())