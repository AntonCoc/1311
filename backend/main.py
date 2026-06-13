"""Main FastAPI application for AI Self-Evolving Chat."""

import os
import sys
import signal
import asyncio
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json

from .ollama import OllamaClient, TOOL_SYSTEM_PROMPT
from .chat import Conversation, process_response_with_tools, detect_improve_command, format_conversation_for_display
from .improve import generate_improvement, ImprovementResult, get_project_summary
from .patch import apply_patch, validate_patch, get_patch_log, PatchResult
from .tools import scan_project


# Global state
ollama_client: Optional[OllamaClient] = None
conversation: Optional[Conversation] = None
restart_requested = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    global ollama_client, conversation

    # Startup
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    base_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    ollama_client = OllamaClient(base_url=base_url, model=model)
    conversation = Conversation()

    print(f"Starting AI Self-Evolving Chat...")
    print(f"Ollama URL: {base_url}")
    print(f"Model: {model}")

    # Check Ollama availability
    if await ollama_client.is_available():
        print("Ollama connection: OK")
    else:
        print("Ollama connection: UNAVAILABLE (will retry on requests)")

    yield

    # Shutdown
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="AI Self-Evolving Chat",
    description="Experimental sandbox for AI-assisted code improvement",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    stream: bool = True


class ChatResponse(BaseModel):
    response: str
    tool_results: list[dict] = []
    conversation: list[dict] = []


class ImproveRequest(BaseModel):
    focus: Optional[str] = None


class ImproveResponse(BaseModel):
    success: bool
    patch: Optional[str] = None
    message: str
    files_analyzed: int
    total_lines: int


class ApplyPatchRequest(BaseModel):
    patch: str
    description: str = "Applied via chat"


class ApplyPatchResponse(BaseModel):
    success: bool
    message: str
    files_modified: list[str] = []
    restart_required: bool = False


class StatusResponse(BaseModel):
    ollama_connected: bool
    model: str
    conversation_length: int
    project_files: int
    project_lines: int


# API Endpoints
@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "service": "AI Self-Evolving Chat"}


@app.get("/status", response_model=StatusResponse)
async def get_status():
    """Get system status."""
    global ollama_client, conversation

    ollama_connected = False
    if ollama_client:
        ollama_connected = await ollama_client.is_available()

    project = scan_project()

    return StatusResponse(
        ollama_connected=ollama_connected,
        model=ollama_client.model if ollama_client else "unknown",
        conversation_length=len(conversation.messages) if conversation else 0,
        project_files=len(project["files"]),
        project_lines=project["total_lines"],
    )


@app.get("/models")
async def list_models():
    """List available Ollama models."""
    global ollama_client

    if not ollama_client:
        raise HTTPException(503, "Ollama client not initialized")

    models = await ollama_client.list_models()
    return {"models": models}


@app.post("/model")
async def set_model(model: str):
    """Set the current Ollama model."""
    global ollama_client

    if not ollama_client:
        raise HTTPException(503, "Ollama client not initialized")

    ollama_client.set_model(model)
    return {"model": model}


@app.get("/project")
async def get_project_info():
    """Get project information."""
    summary = get_project_summary()
    return summary


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message and get a response."""
    global ollama_client, conversation

    if not ollama_client or not conversation:
        raise HTTPException(503, "System not initialized")

    # Check for /improve command
    is_improve, focus = detect_improve_command(request.message)
    if is_improve:
        result = await generate_improvement(ollama_client, focus)
        return ChatResponse(
            response=f"**Improvement Analysis**\n\n{result.message}\n\nFiles analyzed: {result.files_analyzed}\nTotal lines: {result.total_lines}",
            tool_results=[],
            conversation=format_conversation_for_display(conversation.messages),
        )

    # Add user message to conversation
    conversation.add_message("user", request.message)

    # Get response from Ollama
    try:
        response_text = ""
        async for chunk in ollama_client.chat_stream(
            messages=conversation.get_context()[-10:],  # Last 10 messages
            system_prompt=TOOL_SYSTEM_PROMPT,
        ):
            response_text += chunk

        # Process any tool commands in the response
        processed_response, tool_results = await process_response_with_tools(response_text)

        # Add assistant response to conversation
        conversation.add_message("assistant", processed_response)

        return ChatResponse(
            response=processed_response,
            tool_results=tool_results,
            conversation=format_conversation_for_display(conversation.messages),
        )
    except Exception as e:
        raise HTTPException(502, f"Ollama error: {str(e)}")


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Stream chat response."""
    global ollama_client, conversation

    if not ollama_client or not conversation:
        raise HTTPException(503, "System not initialized")

    # Check for /improve command
    is_improve, focus = detect_improve_command(request.message)
    if is_improve:
        result = await generate_improvement(ollama_client, focus)

        async def generate():
            yield f"data: {json.dumps({'type': 'improve', 'message': result.message, 'patch': result.patch, 'files_analyzed': result.files_analyzed, 'total_lines': result.total_lines})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")

    # Add user message to conversation
    conversation.add_message("user", request.message)

    async def generate():
        response_text = ""
        try:
            async for chunk in ollama_client.chat_stream(
                messages=conversation.get_context()[-10:],
                system_prompt=TOOL_SYSTEM_PROMPT,
            ):
                response_text += chunk
                yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"

            # Process tools after streaming
            processed_response, tool_results = await process_response_with_tools(response_text)

            if tool_results:
                yield f"data: {json.dumps({'type': 'tools', 'results': tool_results})}\n\n"

            conversation.add_message("assistant", processed_response)
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.post("/improve", response_model=ImproveResponse)
async def improve(request: ImproveRequest = None):
    """Generate an improvement suggestion."""
    global ollama_client

    if not ollama_client:
        raise HTTPException(503, "Ollama client not initialized")

    focus = request.focus if request else None
    result = await generate_improvement(ollama_client, focus)

    return ImproveResponse(
        success=result.success,
        patch=result.patch,
        message=result.message,
        files_analyzed=result.files_analyzed,
        total_lines=result.total_lines,
    )


@app.post("/validate-patch")
async def validate_patch_endpoint(patch: str):
    """Validate a patch without applying it."""
    valid, message = validate_patch(patch)
    return {"valid": valid, "message": message}


@app.post("/apply-patch", response_model=ApplyPatchResponse)
async def apply_patch_endpoint(request: ApplyPatchRequest):
    """Apply a patch to the project."""
    result = apply_patch(request.patch, request.description)

    # Check if restart is needed
    restart_required = any(
        f.endswith(".py") or f.endswith("requirements.txt")
        for f in result.files_modified
    )

    return ApplyPatchResponse(
        success=result.success,
        message=result.message,
        files_modified=result.files_modified,
        restart_required=restart_required,
    )


@app.get("/patch-log")
async def get_patch_log_endpoint():
    """Get the patch log."""
    log = get_patch_log()
    return {"log": log}


@app.post("/clear")
async def clear_conversation():
    """Clear conversation history."""
    global conversation

    if conversation:
        conversation.clear()

    return {"status": "cleared"}


@app.post("/restart")
async def restart_backend():
    """Request backend restart."""
    global restart_requested
    restart_requested = True

    # In a few seconds, exit and let the runner restart us
    asyncio.create_task(delayed_exit(2))

    return {"status": "restarting"}


async def delayed_exit(delay: int):
    """Exit after delay for restart."""
    await asyncio.sleep(delay)
    print("Restart requested, exiting...")
    os.kill(os.getpid(), signal.SIGTERM)


def run_server():
    """Run the FastAPI server."""
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    run_server()
