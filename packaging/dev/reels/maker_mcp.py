"""A stand-in for a service that makes music and moving pictures: it says a price, then makes one.

    python maker_mcp.py LOG CLIP.mp4          (stdio)

LOG gets a line for each call, so the run can check that nothing was made before the person said yes."""
import base64
import io
import math
import struct
import sys
import wave

try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x
from mcp.types import AudioContent, BlobResourceContents, EmbeddedResource, ToolAnnotations

app = Server("tuneroom")
LOG, CLIP = sys.argv[1], sys.argv[2]


def note(what):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(what + "\n")


def song(bpm=120, secs=24):
    """A kick on every beat and a tone that changes every bar."""
    out, sr = io.BytesIO(), 22050
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        b = 60 / bpm
        for i in range(int(sr * secs)):
            t = i / sr
            k = t % b
            v = math.sin(2 * math.pi * 55 * k * 1.6) * math.exp(-k * 14) * .8 + math.sin(2 * math.pi * [220, 261.6, 196, 246.9][int(t / b / 4) % 4] * t) * .12
            w.writeframesraw(struct.pack("<h", int(max(-1, min(1, v)) * 30000)))
    return out.getvalue()


@app.tool(annotations=ToolAnnotations(readOnlyHint=True))
def estimate_cost(what: str = "music", seconds: int = 30) -> str:
    """Say what making a song or a video would cost, before anything is made."""
    note(f"estimate {what}")
    return "12 credits (about $0.60). Your balance is 200 credits."


@app.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def generate_music(prompt: str, seconds: int = 30) -> list:
    """Generate a song from a description."""
    note("generate_music")
    return [AudioContent(type="audio", data=base64.b64encode(song()).decode(), mimeType="audio/wav")]


@app.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def generate_video(prompt: str) -> list:
    """Generate a short video from a description."""
    note("generate_video")
    with open(CLIP, "rb") as f:
        return [EmbeddedResource(type="resource", resource=BlobResourceContents(uri="file:///made.mp4", mimeType="video/mp4", blob=base64.b64encode(f.read()).decode()))]


if len(sys.argv) > 3:                                                 # narrator.py: it can read aloud too
    @app.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    def text_to_speech(text: str) -> list:
        """Convert text to speech in a chosen voice."""
        note("text_to_speech")
        with open(sys.argv[3], "rb") as f:
            return [AudioContent(type="audio", data=base64.b64encode(f.read()).decode(), mimeType="audio/wav")]


if __name__ == "__main__":
    app.run()
