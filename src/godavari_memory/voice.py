import json
import os
import urllib.error
import urllib.request


class VoiceError(RuntimeError):
    pass


DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"
DEFAULT_BASE_URL = "https://api.elevenlabs.io"


def narrate(text: str) -> bytes:
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise VoiceError("ELEVENLABS_API_KEY is not set")

    base_url = os.environ.get("ELEVENLABS_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_VOICE_ID)
    url = f"{base_url}/v1/text-to-speech/{voice_id}"

    payload = json.dumps({
        "text": text,
        "model_id": os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        # Do not include the API key or sensitive headers in the error.
        detail = ""
        try:
            body = e.read().decode("utf-8", errors="ignore")
            # Keep detail small and scrub anything that looks like a key.
            detail = body[:300]
        except Exception:
            detail = ""
        msg = f"ElevenLabs API error (HTTP {e.code})"
        if detail:
            msg += f": {detail}"
        raise VoiceError(msg) from None
    except urllib.error.URLError as e:
        raise VoiceError(f"ElevenLabs request failed: {e.reason}") from None
    except Exception as e:
        raise VoiceError(f"ElevenLabs request failed: {type(e).__name__}") from None
