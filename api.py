# api.py
from fastapi import FastAPI, BackgroundTasks
import docker
import uuid
import os
from fastpix_client import fastpix_summarise

app = FastAPI()
docker_client = docker.from_env()

# The URL where bot containers will send callbacks. 
# "http://host.docker.internal:8000" is typical for local macOS Docker-to-Host communication.
YOUR_CALLBACK_URL = os.environ.get("BASE_URL", "http://host.docker.internal:8000")

@app.post("/bot")
async def create_bot(
    meeting_url: str,
    bot_name: str = "Notes Bot",
    background_tasks: BackgroundTasks = None
):
    """
    Spin up a bot container for a meeting.
    Returns immediately — bot runs in background.
    """
    meeting_id = str(uuid.uuid4())

    background_tasks.add_task(
        launch_bot_container,
        meeting_id=meeting_id,
        meeting_url=meeting_url,
        bot_name=bot_name,
        platform=detect_platform(meeting_url)
    )

    return {
        "bot_id": meeting_id,
        "status": "starting",
        "message": "Bot is being dispatched"
    }

def launch_bot_container(
    meeting_id: str,
    meeting_url: str,
    bot_name: str,
    platform: str
):
    """Spin up one Docker container per meeting."""
    try:
        container = docker_client.containers.run(
            image="your-meeting-bot:latest",
            name=f"bot-{meeting_id}",
            environment={
                "MEETING_URL":   meeting_url,
                "MEETING_ID":    meeting_id,
                "PLATFORM":      platform,
                "BOT_NAME":      bot_name,
                "CALLBACK_URL":  YOUR_CALLBACK_URL,
            },
            volumes={
                # Share a recordings directory between containers
                # and your host server
                "./audio_recordings": {
                    "bind": "/app/audio_recordings",
                    "mode": "rw"
                },
                "/data/debug": {
                    "bind": "/debug",
                    "mode": "rw"
                }
            },
            # Resource limits — important so one bot
            # doesn't eat all your server RAM
            mem_limit="1.5g",
            cpu_quota=75000,    # 75% of one CPU core
            shm_size="512m",    # Chrome shared memory
            detach=True,
            remove=True,        # auto-delete container when done
        )

        print(f"Container started: bot-{meeting_id}")

    except Exception as e:
        print(f"Failed to start container: {e}")
        # Notify your API of the failure
        notify_status(meeting_id, "failed", error=str(e))

def detect_platform(url: str) -> str:
    if "zoom.us"             in url: return "zoom"
    if "meet.google.com"     in url: return "meet"
    if "teams.microsoft.com" in url: return "teams"
    return "unknown"

# ── Callback endpoints — bot containers call these ─────────────────────────

@app.post("/bot-status")
async def bot_status(data: dict):
    """Bot container reports its current status."""
    print(f"Bot {data['meeting_id']} → {data['status']}")
    # Update your database here
    return {"ok": True}

@app.post("/bot-done")
async def bot_done(data: dict, background_tasks: BackgroundTasks):
    """Bot finished recording — trigger your transcription pipeline."""
    meeting_id = data["meeting_id"]
    wav_path   = data["wav_path"]

    print(f"Recording ready for {meeting_id}: {wav_path}")

    # Kick off your transcription + summarisation pipeline
    background_tasks.add_task(
        process_recording,
        meeting_id=meeting_id,
        wav_path=wav_path
    )

    return {"ok": True}

@app.post("/bot-participants")
async def bot_participants(data: dict):
    """Bot reports who was in the meeting."""
    print(f"Participants for {data['meeting_id']}: {data['participants']}")
    # Save to your database
    return {"ok": True}

def process_recording(meeting_id: str, wav_path: str):
    """Hand off to your transcription + summarisation pipeline."""
    print(f"Starting FastPix summarisation for {meeting_id}: {wav_path}")
    
    try:
        # Use FastPix for both transcription and summarisation
        result = fastpix_summarise(wav_path)
        
        # Accessing the summary text (adjust based on FastPix actual response)
        summary = result.get("summary", {}).get("text", "No summary text found.")
        print(f"Summary for {meeting_id}: {summary}")
        
        # SAVE THE SUMMARY TO A FILE
        summary_path = wav_path.replace(".wav", "-summary.json")
        with open(summary_path, "w") as f:
            import json
            json.dump({
                "meeting_id": meeting_id,
                "summary": summary,
                "full_response": result
            }, f, indent=4)
        print(f"Summary saved to: {summary_path}")
        
        # Next steps: Store in DB, send to Slack/Email
        # save_to_db(meeting_id, summary)
        # send_notification(meeting_id, summary)
        
    except Exception as e:
        print(f"Error processing recording with FastPix: {e}")

def notify_status(meeting_id: str, status: str, error: str = None):
    # This is a placeholder for notifying your own error handling system
    print(f"Bot {meeting_id} status updated to {status}. Error: {error}")

if __name__ == "__main__":
    import uvicorn
    # Use 0.0.0.0 to listen on all interfaces (required for Docker connectivity)
    print(f"Starting API server on http://0.0.0.0:8000")
    print(f"Callbacks will be expected at: {YOUR_CALLBACK_URL}")
    uvicorn.run(app, host="0.0.0.0", port=8000)