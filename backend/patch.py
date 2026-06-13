"""Patch/diff system for applying code improvements."""

import re
import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import dataclass


PROJECT_ROOT = Path(__file__).parent.parent.resolve()
PATCH_LOG_FILE = PROJECT_ROOT / "patch_log.txt"
BACKUP_DIR = PROJECT_ROOT / ".patch_backups"


@dataclass
class Hunk:
    """A single hunk in a diff."""
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[str]


@dataclass
class FilePatch:
    """Patch for a single file."""
    old_path: str
    new_path: str
    hunks: list[Hunk]


@dataclass
class PatchResult:
    """Result of applying a patch."""
    success: bool
    message: str
    files_modified: list[str]
    error: Optional[str] = None


def log_patch(patch_content: str, description: str = "") -> None:
    """Append patch to log file."""
    timestamp = datetime.now().isoformat()
    log_entry = f"\n{'='*60}\n[{timestamp}] {description}\n{'='*60}\n{patch_content}\n"

    PATCH_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(PATCH_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry)


def create_backup(file_path: Path) -> Optional[Path]:
    """Create a backup of a file before modification."""
    if not file_path.exists():
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"{file_path.name}.{timestamp}.bak"
    backup_path = BACKUP_DIR / backup_name

    backup_path.write_bytes(file_path.read_bytes())
    return backup_path


def parse_hunk_header(line: str) -> Optional[tuple[int, int, int, int]]:
    """Parse a hunk header like @@ -1,4 +1,5 @@."""
    pattern = r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@'
    match = re.match(pattern, line)
    if not match:
        return None

    old_start = int(match.group(1))
    old_count = int(match.group(2)) if match.group(2) else 1
    new_start = int(match.group(3))
    new_count = int(match.group(4)) if match.group(4) else 1

    return old_start, old_count, new_start, new_count


def parse_patch(patch_text: str) -> list[FilePatch]:
    """Parse unified diff format into structured patches."""
    patches = []
    current_patch = None
    current_hunk = None

    lines = patch_text.split("\n")

    for line in lines:
        # File header
        if line.startswith("--- a/"):
            if current_patch:
                if current_hunk:
                    current_patch.hunks.append(current_hunk)
                patches.append(current_patch)
            current_patch = FilePatch(
                old_path=line[6:].strip(),
                new_path="",
                hunks=[]
            )
        elif line.startswith("+++ b/"):
            if current_patch:
                current_patch.new_path = line[6:].strip()
        # Hunk header
        elif line.startswith("@@"):
            if current_patch and current_hunk:
                current_patch.hunks.append(current_hunk)
            parsed = parse_hunk_header(line)
            if parsed:
                current_hunk = Hunk(
                    old_start=parsed[0],
                    old_count=parsed[1],
                    new_start=parsed[2],
                    new_count=parsed[3],
                    lines=[]
                )
        # Hunk content
        elif current_hunk is not None:
            # Only include context, addition, and removal lines
            if line.startswith(" ") or line.startswith("+") or line.startswith("-"):
                current_hunk.lines.append(line)
            elif line.startswith("\\"):
                # "\ No newline at end of file" - ignore
                pass

    # Add final hunk and patch
    if current_patch:
        if current_hunk:
            current_patch.hunks.append(current_hunk)
        patches.append(current_patch)

    return patches


def apply_hunk(content: str, hunk: Hunk) -> str:
    """Apply a single hunk to file content."""
    lines = content.split("\n")

    # Handle Windows line endings
    if content.endswith("\r\n"):
        lines = content[:-2].split("\n")

    # Get the lines to modify (0-indexed)
    start_idx = hunk.old_start - 1
    if start_idx < 0:
        start_idx = 0

    # Build the new content
    new_lines = []

    # Lines before the hunk
    new_lines.extend(lines[:start_idx])

    # Process hunk lines
    for hunk_line in hunk.lines:
        if hunk_line.startswith(" "):
            # Context line - keep from original
            new_lines.append(hunk_line[1:])
        elif hunk_line.startswith("+"):
            # Added line
            new_lines.append(hunk_line[1:])
        elif hunk_line.startswith("-"):
            # Removed line - skip (don't add to new_lines)
            pass

    # Lines after the hunk
    end_idx = start_idx + hunk.old_count
    if end_idx < len(lines):
        new_lines.extend(lines[end_idx:])

    return "\n".join(new_lines)


def apply_patch_to_file(patch: FilePatch, project_root: Path) -> tuple[bool, str]:
    """Apply a file patch."""
    file_path = project_root / patch.old_path

    if not file_path.exists():
        return False, f"File not found: {patch.old_path}"

    # Create backup
    backup_path = create_backup(file_path)
    if not backup_path:
        return False, f"Could not create backup for {patch.old_path}"

    try:
        content = file_path.read_text(encoding="utf-8")

        # Apply each hunk
        for hunk in patch.hunks:
            content = apply_hunk(content, hunk)

        # Write the modified content
        file_path.write_text(content, encoding="utf-8")
        return True, f"Applied patch to {patch.old_path}"
    except Exception as e:
        # Restore from backup on error
        if backup_path and backup_path.exists():
            file_path.write_bytes(backup_path.read_bytes())
        return False, f"Error applying patch: {str(e)}"


def validate_patch(patch_text: str) -> tuple[bool, str]:
    """Validate a patch before applying."""
    patches = parse_patch(patch_text)

    if not patches:
        return False, "No valid patches found in text"

    for patch in patches:
        file_path = PROJECT_ROOT / patch.old_path

        # Check safety
        if not is_safe_patch_path(file_path):
            return False, f"Blocked: {patch.old_path} is a protected file"

        # Check if file exists (for modifications)
        if not file_path.exists() and not patch.new_path.startswith("/dev/null"):
            # Check if it's a new file being created
            if patch.old_path != "/dev/null" and len(patch.hunks) == 0:
                return False, f"File does not exist: {patch.old_path}"

    # Check patch size
    total_lines = patch_text.count("\n")
    if total_lines > 500:
        return False, "Patch too large (max 500 lines)"

    return True, "Patch is valid"


def is_safe_patch_path(path: Path) -> bool:
    """Check if a path is safe for patching."""
    try:
        resolved = path.resolve()
        if not str(resolved).startswith(str(PROJECT_ROOT)):
            return False

        # Check forbidden parts
        for part in resolved.parts:
            if part in {".env", ".env.local", "credentials", "secrets", ".git"}:
                return False

        # Check extension
        forbidden_extensions = {".env", ".pem", ".key", ".p12"}
        if path.suffix.lower() in forbidden_extensions:
            return False

        return True
    except Exception:
        return False


def apply_patch(patch_text: str, description: str = "Applied via /improve") -> PatchResult:
    """Apply a unified diff patch to the project."""
    # Validate first
    valid, msg = validate_patch(patch_text)
    if not valid:
        return PatchResult(False, msg, [], msg)

    # Parse the patch
    patches = parse_patch(patch_text)

    if not patches:
        return PatchResult(False, "No patches to apply", [], "Empty patch")

    files_modified = []
    errors = []

    for patch in patches:
        if patch.old_path == "/dev/null":
            # File deletion - skip for safety
            errors.append(f"Skipped deletion of {patch.new_path}")
            continue

        file_path = PROJECT_ROOT / patch.old_path

        # Handle new files
        if not file_path.exists() and patch.old_path.startswith("b/"):
            # This might be a new file
            new_path = PROJECT_ROOT / patch.old_path[2:]
            new_path.parent.mkdir(parents=True, exist_ok=True)
            # Extract content from hunks
            content_lines = []
            for hunk in patch.hunks:
                for line in hunk.lines:
                    if line.startswith("+"):
                        content_lines.append(line[1:])
            new_path.write_text("\n".join(content_lines), encoding="utf-8")
            files_modified.append(patch.old_path[2:])
            continue
        elif not file_path.exists():
            errors.append(f"File not found: {patch.old_path}")
            continue

        # Apply the patch
        success, message = apply_patch_to_file(patch, PROJECT_ROOT)
        if success:
            files_modified.append(patch.old_path)
        else:
            errors.append(message)

    if errors:
        return PatchResult(False, "Some patches failed", files_modified, "; ".join(errors))

    # Log successful patch
    log_patch(patch_text, description)

    return PatchResult(True, f"Applied {len(files_modified)} file(s)", files_modified)


def get_patch_log() -> str:
    """Read the patch log file."""
    if PATCH_LOG_FILE.exists():
        return PATCH_LOG_FILE.read_text(encoding="utf-8")
    return "No patches have been applied yet."


def get_pending_changes() -> list[dict]:
    """Get list of pending changes from backups."""
    changes = []
    if BACKUP_DIR.exists():
        for backup_file in sorted(BACKUP_DIR.iterdir()):
            if backup_file.suffix == ".bak":
                # Parse timestamp from filename
                parts = backup_file.stem.split(".")
                if len(parts) >= 2:
                    timestamp = parts[-1]
                    original_name = ".".join(parts[:-1])
                    changes.append({
                        "file": original_name,
                        "timestamp": timestamp,
                        "backup_path": str(backup_file),
                    })
    return changes
