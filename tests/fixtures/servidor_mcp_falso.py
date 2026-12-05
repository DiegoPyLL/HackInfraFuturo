"""Servidor MCP mínimo (stdio) que imita los nombres y formatos de Croma y ElevenLabs. Solo para tests."""
import base64

from mcp.server.fastmcp import FastMCP
from mcp.types import BlobResourceContents, EmbeddedResource

app = FastMCP("falso")


@app.tool()
def cl_leychile_norms_search_v1(query: str = "", per_page: int = 20) -> dict:
    return {"data": {"results": [{"norm_id": "141599", "name": "Ley 19628", "title": query.upper()}], "per_page": per_page}}


@app.tool()
def cl_leychile_norm_v1(norm_id: str, offset: int = 0, limit: int = 100) -> dict:
    return {"data": {"found": True, "norm": {"norm_id": norm_id, "offset": offset, "limit": limit}}}


@app.tool()
def text_to_speech(text: str, language: str = "en", voice_id: str = "") -> EmbeddedResource:
    blob = base64.b64encode(f"{language}:{voice_id}:{text}".encode()).decode()
    return EmbeddedResource(type="resource", resource=BlobResourceContents(uri="elevenlabs://a.mp3", mimeType="audio/mpeg", blob=blob))


@app.tool()
def falla() -> str:
    raise ValueError("se cayó")


if __name__ == "__main__":
    app.run()
