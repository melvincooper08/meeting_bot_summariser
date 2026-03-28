import os
import sys
import json

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    if os.path.exists(".env"):
        with open(".env", "r") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.strip().split("=", 1)
                    os.environ[k] = v

from fastpix_client import fastpix_summarise

def main():
    if len(sys.argv) < 2:
        print("Usage: python summarise_audio.py <audio_path> [access_token_id] [secret_key]")
        sys.exit(1)

    audio_path = sys.argv[1]
    
    access_token_id = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("FASTPIX_ACCESS_TOKEN_ID")
    secret_key = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("FASTPIX_SECRET_KEY")

    if not access_token_id or not secret_key:
        print("Error: Missing credentials. Set env vars or pass them as arguments.")
        sys.exit(1)

    print(f"Summarising: {audio_path}...")
    try:
        result = fastpix_summarise(audio_path, access_token_id=access_token_id, secret_key=secret_key)
        print("\n--- Result ---")
        print(json.dumps(result, indent=2))
        
        summary = result.get("summary", {}).get("text")
        if summary:
            print(f"\nSummary: {summary}")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
