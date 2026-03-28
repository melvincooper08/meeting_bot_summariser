import requests
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # Manual loader if python-dotenv isn't installed
    if os.path.exists(".env"):
        with open(".env", "r") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.strip().split("=", 1)
                    os.environ[k] = v

def fastpix_summarise(input_source, access_token_id=None, secret_key=None, summary_length=120):
    """
    Summarise an audio/video source using the FastPix API with Basic Authentication.
    Handles both public URLs and local file uploads (two-step process).
    """
    if not access_token_id:
        access_token_id = os.environ.get("FASTPIX_ACCESS_TOKEN_ID")
    if not secret_key:
        secret_key = os.environ.get("FASTPIX_SECRET_KEY")
    
    if not access_token_id or not secret_key:
        raise ValueError("Both FastPix Access Token ID and Secret Key are required.")

    is_url = input_source.startswith(("http://", "https://"))

    if is_url:
        # Case 1: Public URL input
        # Using the one-step endpoint as previously indicated
        url = "https://api.fastpix.co/v1/on-demand"
        payload = {
            "inputs": [
                {
                    "type": "audio" if ".mp3" in input_source or ".wav" in input_source else "video",
                    "url": input_source
                }
            ],
            "summary": {
                "generate": "true",
                "summaryLength": summary_length
            },
            "accessPolicy": "public"
        }
        
        response = requests.post(
            url,
            auth=(access_token_id, secret_key),
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    else:
        # Case 2: Local File Upload (Two-Step Process)
        if not os.path.exists(input_source):
            raise FileNotFoundError(f"File not found: {input_source}")

        # Step 1: Get signed upload URL
        upload_init_url = "https://api.fastpix.co/v1/on-demand/upload"
        init_payload = {
            "corsOrigin": "*",
            "pushMediaSettings": {
                "summary": {
                    "generate": "true",
                    "summaryLength": summary_length
                },
                "accessPolicy": "public"
            }
        }
        
        print(f"Requesting signed upload URL from {upload_init_url}...")
        init_response = requests.post(
            upload_init_url,
            auth=(access_token_id, secret_key),
            json=init_payload
        )
        init_response.raise_for_status()
        init_data = init_response.json()
        
        if not init_data.get("success"):
            raise Exception(f"Failed to initiate upload: {init_data}")
        
        signed_url = init_data["data"]["url"]
        upload_id = init_data["data"]["uploadId"]

        # Step 2: Upload binary content via PUT
        print(f"Uploading {input_source} to signed URL (Upload ID: {upload_id})...")
        with open(input_source, "rb") as f:
            # Determine content type (though curl used video/wav, we can be slightly more specific)
            content_type = "video/wav" if input_source.endswith(".wav") else "application/octet-stream"
            
            put_response = requests.put(
                signed_url,
                data=f,
                headers={"Content-Type": content_type}
            )
            put_response.raise_for_status()
        
        print("Upload successful.")
        return init_data  # Returning the initial response which contains the uploadId for status tracking


