"""Ollama API client wrapper for chat completions."""

import httpx
from typing import AsyncGenerator, Optional
import json


class OllamaClient:
    """Client for interacting with Ollama API."""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3.2"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = 120.0

    async def is_available(self) -> bool:
        """Check if Ollama server is running and model is available."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code == 200:
                    models = response.json().get("models", [])
                    return any(m.get("name", "").startswith(self.model) for m in models)
                return False
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        """List available models from Ollama."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code == 200:
                    models = response.json().get("models", [])
                    return [m.get("name", "") for m in models]
                return []
        except Exception:
            return []

    async def chat_stream(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        system_prompt: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion from Ollama."""
        formatted_messages = []

        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        formatted_messages.extend(messages)

        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "stream": True,
        }

        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if "message" in data:
                                content = data["message"].get("content", "")
                                if content:
                                    yield content
                        except json.JSONDecodeError:
                            continue

    async def chat_complete(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Get complete chat response from Ollama (non-streaming)."""
        formatted_messages = []

        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        formatted_messages.extend(messages)

        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")

    def set_model(self, model: str) -> None:
        """Set the model to use."""
        self.model = model


# Default system prompt for the self-evolving chat
SYSTEM_PROMPT = """You are an AI assistant with file manipulation capabilities in a self-evolving sandbox environment.

You have access to these tools that you can invoke by writing special commands:

1. [TOOL:list_files] - List all files in the project
2. [TOOL:read_file] path/to/file.txt - Read a file's contents
3. [TOOL:write_file] path/to/file.txt followed by content on next lines ending with [END_FILE]

GUIDELINES:
- Be helpful and precise in your responses
- When asked to analyze code, use read_file to examine it
- When suggesting improvements, be constructive and specific
- Always explain what you're doing before using a tool
- Never modify critical files like .env, credentials, or configuration

For the /improve command, you will analyze the project and generate unified diff patches.
When generating patches:
- Output ONLY valid unified diff format
- Include proper file headers (--- a/file and +++ b/file)
- Make focused, incremental improvements
- Explain your reasoning before the patch

Remember: You are in a sandbox. All operations are logged and require human approval for modifications."""

TOOL_SYSTEM_PROMPT = SYSTEM_PROMPT + """

TOOL USAGE FORMAT:
To use a tool, write it exactly like this:

[TOOL:read_file]
src/App.tsx

Or for list_files:

[TOOL:list_files]

Or for write_file:

[TOOL:write_file]
src/example.txt
This is the content
Second line
[END_FILE]
"""
