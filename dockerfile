# Dockerfile
FROM python:3.11-slim

# Install all system dependencies
RUN apt-get update && apt-get install -y \
    # Browser
    chromium \
    chromium-driver \
    \
    # Virtual display — Chrome needs a screen
    xvfb \
    x11-utils \
    \
    # Virtual audio — capture what Chrome plays
    pulseaudio \
    pulseaudio-utils \
    \
    # Audio/video processing
    ffmpeg \
    \
    # Chrome dependencies
    libnss3 \
    libatk-bridge2.0-0 \
    libdrm2 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libxss1 \
    libxtst6 \
    \
    && rm -rf /var/lib/apt/lists/*

# Install Python packages
RUN pip install \
    playwright \
    aiohttp \
    aiofiles \
    requests \
    python-dotenv


# Install Playwright's bundled Chromium
RUN playwright install chromium
RUN playwright install-deps chromium

WORKDIR /app
COPY . .

# The entrypoint — runs one bot per container
CMD ["python", "bot.py"]