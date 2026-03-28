# recorder.py
import subprocess
import os
import signal
import time

class AudioRecorder:
    def __init__(self, meeting_id: str, output_dir: str = "./audio_recordings"):
        self.meeting_id = meeting_id
        self.output_dir = output_dir
        self.wav_path   = f"{output_dir}/{meeting_id}.wav"
        self.process    = None

    def start(self):
        """Start recording from PulseAudio virtual speaker."""
        os.makedirs(self.output_dir, exist_ok=True)

        self.process = subprocess.Popen([
            "ffmpeg",
            "-f", "pulse",
            "-channel_layout", "stereo",
            "-i", "virtual_speaker.monitor",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            self.wav_path,
            "-y",
            "-loglevel", "warning"
        ])

        print(f"[RECORDER] Recording started → {self.wav_path}", flush=True)

    def stop(self) -> str:
        """
        Stop ffmpeg gracefully with SIGTERM, then SIGKILL if it won't die.
        Uses a timeout on wait() so it can never block the container exit.
        """
        if self.process is None:
            print("[RECORDER] No ffmpeg process to stop.", flush=True)
            return self.wav_path

        if self.process.poll() is not None:
            # Already exited on its own
            print("[RECORDER] ffmpeg already exited.", flush=True)
            return self.wav_path

        print("[RECORDER] Sending SIGTERM to ffmpeg...", flush=True)
        try:
            self.process.send_signal(signal.SIGTERM)
        except ProcessLookupError:
            pass  # race condition — already dead

        # Give ffmpeg up to 8 seconds to flush and close the WAV header
        deadline = time.time() + 8
        while time.time() < deadline:
            if self.process.poll() is not None:
                print("[RECORDER] ffmpeg stopped cleanly.", flush=True)
                return self.wav_path
            time.sleep(0.2)

        # Still alive — force kill
        print("[RECORDER] ffmpeg did not stop — sending SIGKILL.", flush=True)
        try:
            self.process.kill()
            self.process.wait(timeout=3)
        except Exception as e:
            print(f"[RECORDER] SIGKILL error (ignored): {e}", flush=True)

        print(f"[RECORDER] Recording stopped. File: {self.wav_path}", flush=True)
        return self.wav_path

    def get_file_size_mb(self) -> float:
        if os.path.exists(self.wav_path):
            return os.path.getsize(self.wav_path) / (1024 * 1024)
        return 0