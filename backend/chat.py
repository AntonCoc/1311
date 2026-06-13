"""Chat message handling and conversation management."""

import re
from typing import Optional
from dataclasses import dataclass, field

from .tools import execute_tool, parse_tool_command, TOOL_SYSTEM_PROMPT


@dataclass
class Message:
    """A chat message."""
    role: str  # "user", "assistant", "system", "tool"
    content: str
    tool_name: Optional[str] = None
    tool_result: Optional[str] = None


@dataclass
class Conversation:
    """Manages a conversation with context."""
    messages: list[Message] = field(default_factory=list)
    max_context: int = 20  # Maximum messages to keep

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation."""
        self.messages.append(Message(role=role, content=content))
        # Trim old messages if needed
        if len(self.messages) > self.max_context:
            # Keep system message if present
            system_msgs = [m for m in self.messages if m.role == "system"]
            other_msgs = [m for m in self.messages if m.role != "system"]
            # Keep most recent messages
            other_msgs = other_msgs[-(self.max_context - len(system_msgs)):]
            self.messages = system_msgs + other_msgs

    def add_tool_result(self, tool_name: str, result: str) -> None:
        """Add a tool result message."""
        self.messages.append(Message(
            role="tool",
            content=result,
            tool_name=tool_name,
            tool_result=result,
        ))

    def get_context(self) -> list[dict]:
        """Get messages formatted for LLM API."""
        return [
            {"role": m.role, "content": m.content}
            for m in self.messages
            if m.role in ("user", "assistant", "system")
        ]

    def clear(self) -> None:
        """Clear conversation history."""
        self.messages = []


def parse_tool_commands(text: str) -> list[tuple[str, str, str]]:
    """Parse all tool commands from text.

    Returns list of (tool_name, args, full_command).
    """
    commands = []
    pattern = r'\[TOOL:(\w+)\]([^\[]*?)(?=\[TOOL:|\Z)'

    for match in re.finditer(pattern, text, re.DOTALL):
        tool_name = match.group(1)
        args = match.group(2).strip()
        # Handle write_file specially - it needs content after args
        if tool_name == "write_file":
            # The args include the file path and content
            pass
        commands.append((tool_name, args, match.group(0)))

    return commands


async def process_response_with_tools(response: str) -> tuple[str, list[dict]]:
    """Process LLM response, executing any tool commands.

    Returns (clean_response, tool_results).
    """
    commands = parse_tool_commands(response)

    if not commands:
        return response, []

    tool_results = []
    clean_parts = []
    last_end = 0

    for tool_name, args, full_match in commands:
        # Find position of this match
        start = response.find(full_match, last_end)
        if start > last_end:
            clean_parts.append(response[last_end:start])

        # Execute the tool
        result = execute_tool(tool_name, args, args)

        tool_results.append({
            "tool": tool_name,
            "args": args[:100],  # Truncate args for display
            "success": result.success,
            "output": result.output[:500] if result.success else "",
            "error": result.error[:200] if result.error else "",
        })

        # Add tool result to response
        if result.success:
            clean_parts.append(f"\n**[TOOL: {tool_name}]**\n```\n{result.output}\n```\n")
        else:
            clean_parts.append(f"\n**[TOOL: {tool_name}]** Error: {result.error}\n")

        last_end = start + len(full_match)

    # Add remaining text
    if last_end < len(response):
        clean_parts.append(response[last_end:])

    return "".join(clean_parts), tool_results


def detect_improve_command(message: str) -> tuple[bool, Optional[str]]:
    """Detect /improve command and extract focus area if any.

    Returns (is_improve, focus_or_none).
    """
    message = message.strip()

    if message == "/improve":
        return True, None

    if message.startswith("/improve "):
        focus = message[9:].strip()
        return True, focus if focus else None

    return False, None


def format_conversation_for_display(messages: list[Message]) -> list[dict]:
    """Format messages for API response."""
    formatted = []

    for msg in messages:
        item = {
            "role": msg.role,
            "content": msg.content,
        }
        if msg.tool_name:
            item["tool_name"] = msg.tool_name
            item["tool_result"] = msg.tool_result
        formatted.append(item)

    return formatted
