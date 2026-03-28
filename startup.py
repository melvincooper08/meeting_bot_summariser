# startup.py
import subprocess
import os
import time

def start_virtual_display():
    """
    Xvfb creates a fake screen that Chrome renders to.
    Without this, Chrome refuses to start on a headless server.
    :99 is the display number — arbitrary but conventional.
    """
    process = subprocess.Popen([
        "Xvfb", ":99",
        "-screen", "0", "1280x720x24",  # 1280x720 resolution, 24-bit colour
        "-ac",           # disable access control
        "-nolisten", "tcp"
    ])
    os.environ["DISPLAY"] = ":99"
    time.sleep(1)  # give it a moment to start
    print("Virtual display started on :99")
    return process

def start_virtual_audio():
    """
    PulseAudio creates a virtual speaker.
    When Chrome plays meeting audio, it goes here.
    FFmpeg then taps this to record.
    """
    # Start PulseAudio daemon
    subprocess.Popen([
        "pulseaudio",
        "--start",
        "--log-target=syslog",
        "--exit-idle-time=-1"   # don't auto-exit when idle
    ])
    time.sleep(1)

    # Create a "null sink" — a virtual speaker with no physical output
    # Chrome will play audio into this sink
    subprocess.run([
        "pactl", "load-module", "module-null-sink",
        "sink_name=virtual_speaker",
        "sink_properties=device.description=VirtualSpeaker"
    ])

    # Set it as the default output
    subprocess.run([
        "pactl", "set-default-sink", "virtual_speaker"
    ])

    # Create a virtual mic (sends silence — bot doesn't speak)
    subprocess.run([
        "pactl", "load-module", "module-virtual-source",
        "master=virtual_speaker.monitor",
        "source_name=virtual_mic"
    ])
    subprocess.run([
        "pactl", "set-default-source", "virtual_mic"
    ])

    print("Virtual audio started")