"""Self-improvement mode for analyzing and generating patches."""

import re
from typing import Optional
from dataclasses import dataclass

from .tools import scan_project, PROJECT_ROOT
from .ollama import OllamaClient


IMPROVE_PROMPT = """You are a code improvement analyzer. Analyze the following project code and suggest specific improvements.

IMPORTANT OUTPUT RULES:
1. Output ONLY valid unified diff format patches
2. Each patch must start with --- a/path and +++ b/path headers
3. Include proper @@ hunk headers @@
4. Make focused, incremental improvements
5. Do NOT output any explanation before or after the patch
6. If you see no improvements needed, output: NO_IMPROVEMENTS_NEEDED

PROJECT STRUCTURE:
{project_structure}

FILE CONTENTS:
{file_contents}

TASK: Identify ONE specific improvement and output a unified diff patch for it.
Focus on: code quality, error handling, documentation, or minor optimizations.
Do NOT remove functionality. Keep changes minimal and safe."""

IMPROVE_PROMPT_WITH_FOCUS = """You are a code improvement analyzer. Analyze the following project code and suggest specific improvements.

User's focus area: {focus}

IMPORTANT OUTPUT RULES:
1. Output ONLY valid unified diff format patches
2. Each patch must start with --- a/path and +++ b/path headers
3. Include proper @@ hunk headers @@
4. Make focused, incremental improvements matching the user's focus
5. Do NOT output any explanation before or after the patch
6. If you see no improvements needed for the focus area, output: NO_IMPROVEMENTS_NEEDED

PROJECT STRUCTURE:
{project_structure}

FILE CONTENTS:
{file_contents}

TASK: Generate a unified diff patch addressing the user's focus area."""


@dataclass
class ImprovementResult:
    """Result of an improvement analysis."""
    success: bool
    patch: Optional[str]
    message: str
    files_analyzed: int
    total_lines: int


def format_project_for_analysis() -> tuple[str, str, int, int]:
    """Format project code for analysis by LLM.

    Returns (structure_info, file_contents, file_count, total_lines).
    """
    project = scan_project()

    # Build structure info
    structure_lines = [f"Total files: {len(project['files'])}", f"Total lines: {project['total_lines']}", ""]

    for file_info in project["files"]:
        structure_lines.append(f"  {file_info['path']} ({file_info['lines']} lines)")

    structure_info = "\n".join(structure_lines)

    # Build file contents
    content_parts = []
    max_file_size = 10000  # Skip very large files

    for file_info in project["files"]:
        if file_info["lines"] > 500:  # Skip very large files
            content_parts.append(f"\n=== {file_info['path']} ===\n[Large file - {file_info['lines']} lines - skipped]")
            continue

        if len(file_info["content"]) > max_file_size:
            content_parts.append(
                f"\n=== {file_info['path']} ===\n[File too large - truncated to first 10000 chars]\n"
                f"{file_info['content'][:max_file_size]}..."
            )
        else:
            content_parts.append(f"\n=== {file_info['path']} ===\n{file_info['content']}")

    file_contents = "\n".join(content_parts)

    return structure_info, file_contents, len(project["files"]), project["total_lines"]


def extract_patch_from_response(response: str) -> Optional[str]:
    """Extract unified diff patch from LLM response."""
    # Check for no improvements marker
    if "NO_IMPROVEMENTS_NEEDED" in response:
        return None

    # Try to find a diff block
    # Look for common diff patterns
    diff_pattern = r'(--- a/.*?(?=--- a/|\Z|```[a-z]*$|\n\n\Z))'
    matches = re.findall(diff_pattern, response, re.DOTALL)

    if matches:
        # Return the first valid diff
        for match in matches:
            if "--- a/" in match and "+++" in match and "@@" in match:
                return match.strip()

    # Alternative: extract code block with diff
    code_block_pattern = r'```(?:diff|patch)?\s*\n(.*?)```'
    code_matches = re.findall(code_block_pattern, response, re.DOTALL)

    for match in code_matches:
        if "--- a/" in match and "@@" in match:
            return match.strip()

    # If response looks like a diff already
    if response.strip().startswith("---"):
        return response.strip()

    return None


async def generate_improvement(
    ollama: OllamaClient,
    focus: Optional[str] = None,
) -> ImprovementResult:
    """Generate an improvement suggestion for the project."""
    # Get project info
    structure_info, file_contents, file_count, total_lines = format_project_for_analysis()

    # Choose prompt
    if focus:
        prompt = IMPROVE_PROMPT_WITH_FOCUS.format(
            focus=focus,
            project_structure=structure_info,
            file_contents=file_contents,
        )
    else:
        prompt = IMPROVE_PROMPT.format(
            project_structure=structure_info,
            file_contents=file_contents,
        )

    # Call Ollama
    try:
        response = await ollama.chat_complete(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are a helpful code improvement assistant that outputs ONLY unified diff format.",
        )
    except Exception as e:
        return ImprovementResult(
            success=False,
            patch=None,
            message=f"Error calling Ollama: {str(e)}",
            files_analyzed=file_count,
            total_lines=total_lines,
        )

    # Extract patch
    patch = extract_patch_from_response(response)

    if patch is None:
        return ImprovementResult(
            success=True,
            patch=None,
            message="No improvements needed at this time.",
            files_analyzed=file_count,
            total_lines=total_lines,
        )

    return ImprovementResult(
        success=True,
        patch=patch,
        message="Generated improvement suggestion",
        files_analyzed=file_count,
        total_lines=total_lines,
    )


def get_project_summary() -> dict:
    """Get a quick summary of the project for display."""
    project = scan_project()

    return {
        "total_files": len(project["files"]),
        "total_lines": project["total_lines"],
        "file_types": project["file_types"],
        "files": [
            {"path": f["path"], "lines": f["lines"]}
            for f in project["files"][:20]  # First 20 files
        ],
    }
