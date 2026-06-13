"""File tools for the AI self-evolving sandbox."""

import os
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


# Project root directory (parent of backend)
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# Forbidden paths that should never be modified
FORBIDDEN_PATHS = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials",
    "secrets",
    ".git",
    "__pycache__",
    "node_modules",
    "package-lock.json",
}

# Allowed file extensions for modification
ALLOWED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".css", ".html",
    ".md", ".txt", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sh", ".bash", ".zsh",
}


@dataclass
class ToolResult:
    """Result of a tool execution."""
    success: bool
    output: str
    error: Optional[str] = None


def is_safe_path(path: Path) -> bool:
    """Check if a path is safe to access/modify."""
    try:
        resolved = path.resolve()
        # Must be under project root
        if not str(resolved).startswith(str(PROJECT_ROOT)):
            return False
        # Check forbidden parts
        for part in resolved.parts:
            if part in FORBIDDEN_PATHS:
                return False
        return True
    except Exception:
        return False


def is_allowed_extension(path: Path) -> bool:
    """Check if file extension is allowed for modification."""
    ext = path.suffix.lower()
    return ext in ALLOWED_EXTENSIONS or ext == ""


def list_files(directory: str = ".") -> ToolResult:
    """List all files in the project directory."""
    try:
        base_path = (PROJECT_ROOT / directory).resolve()
        if not is_safe_path(base_path):
            return ToolResult(False, "", "Access denied: path outside project")

        if not base_path.exists():
            return ToolResult(False, "", f"Directory not found: {directory}")

        files = []
        for root, dirs, filenames in os.walk(base_path):
            # Skip hidden and forbidden directories
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in FORBIDDEN_PATHS]

            for filename in filenames:
                if filename.startswith("."):
                    continue
                full_path = Path(root) / filename
                rel_path = full_path.relative_to(PROJECT_ROOT)
                files.append(str(rel_path))

        files.sort()
        output = "Files in project:\n" + "\n".join(f"  - {f}" for f in files)
        return ToolResult(True, output)
    except Exception as e:
        return ToolResult(False, "", f"Error listing files: {str(e)}")


def read_file(file_path: str) -> ToolResult:
    """Read contents of a file."""
    try:
        path = (PROJECT_ROOT / file_path).resolve()
        if not is_safe_path(path):
            return ToolResult(False, "", "Access denied: path outside project or forbidden")

        if not path.exists():
            return ToolResult(False, "", f"File not found: {file_path}")

        if not path.is_file():
            return ToolResult(False, "", f"Not a file: {file_path}")

        content = path.read_text(encoding="utf-8")
        lines = content.split("\n")
        output = f"File: {file_path} ({len(lines)} lines)\n" + "-" * 40 + "\n" + content
        return ToolResult(True, output)
    except Exception as e:
        return ToolResult(False, "", f"Error reading file: {str(e)}")


def write_file(file_path: str, content: str) -> ToolResult:
    """Write content to a file."""
    try:
        path = (PROJECT_ROOT / file_path).resolve()
        if not is_safe_path(path):
            return ToolResult(False, "", "Access denied: path outside project or forbidden")

        if not is_allowed_extension(path):
            return ToolResult(False, "", f"File extension not allowed: {path.suffix}")

        # Create parent directories if needed
        path.parent.mkdir(parents=True, exist_ok=True)

        # Write the file
        path.write_text(content, encoding="utf-8")
        lines = content.count("\n") + 1
        output = f"Successfully wrote {lines} lines to {file_path}"
        return ToolResult(True, output)
    except Exception as e:
        return ToolResult(False, "", f"Error writing file: {str(e)}")


def parse_tool_command(text: str) -> Optional[tuple[str, str]]:
    """Parse tool command from text.

    Returns tuple of (tool_name, args) or None if no tool found.
    """
    pattern = r'\[TOOL:(\w+)\]'
    match = re.search(pattern, text)
    if match:
        tool_name = match.group(1)
        # Get everything after the tool tag
        args_start = match.end()
        args = text[args_start:].strip()
        return tool_name, args
    return None


def parse_write_file_content(text: str) -> tuple[str, str]:
    """Parse write_file command with content.

    Expects format:
    [TOOL:write_file]
    path/to/file.txt
    content line 1
    content line 2
    [END_FILE]
    """
    lines = text.strip().split("\n")
    if len(lines) < 2:
        return "", ""

    file_path = lines[0].strip()

    # Find [END_FILE] marker
    content_lines = []
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "[END_FILE]":
            break
        content_lines.append(line)

    content = "\n".join(content_lines)
    return file_path, content


def execute_tool(tool_name: str, args: str, full_text: str = "") -> ToolResult:
    """Execute a tool by name with given arguments."""
    tools = {
        "list_files": lambda: list_files(args if args else "."),
        "read_file": lambda: read_file(args),
        "write_file": lambda: write_file(*parse_write_file_content(full_text)),
    }

    if tool_name not in tools:
        return ToolResult(False, "", f"Unknown tool: {tool_name}")

    return tools[tool_name]()


def scan_project() -> dict:
    """Scan the project and return summary of all files."""
    project_info = {
        "files": [],
        "total_lines": 0,
        "file_types": {},
    }

    for root, dirs, filenames in os.walk(PROJECT_ROOT):
        # Skip hidden and forbidden directories
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in FORBIDDEN_PATHS]

        for filename in filenames:
            if filename.startswith("."):
                continue

            full_path = Path(root) / filename
            rel_path = str(full_path.relative_to(PROJECT_ROOT))

            try:
                content = full_path.read_text(encoding="utf-8")
                lines = content.count("\n") + 1
            except Exception:
                content = ""
                lines = 0

            project_info["files"].append({
                "path": rel_path,
                "lines": lines,
                "content": content,
            })
            project_info["total_lines"] += lines

            ext = full_path.suffix.lower()
            project_info["file_types"][ext] = project_info["file_types"].get(ext, 0) + 1

    return project_info
