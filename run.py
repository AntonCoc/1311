#!/usr/bin/env python3
"""
Runner script for AI Self-Evolving Chat.
Starts both the backend and frontend servers.
"""

import os
import sys
import signal
import subprocess
import time
from pathlib import Path


def main():
    """Start the development environment."""
    project_root = Path(__file__).parent.resolve()

    print("=" * 60)
    print("AI Self-Evolving Chat - Development Server")
    print("=" * 60)

    processes = []

    def cleanup(signum=None, frame=None):
        """Clean up all processes."""
        print("\n\nShutting down...")
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        print("Goodbye!")
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    # Start backend
    print("\n[1/2] Starting FastAPI backend on http://localhost:8000...")
    backend_env = os.environ.copy()
    backend_env["PYTHONPATH"] = str(project_root)

    backend_process = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "backend.main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--reload",
        ],
        cwd=project_root,
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    processes.append(backend_process)

    # Wait for backend to start
    time.sleep(2)
    if backend_process.poll() is not None:
        print("ERROR: Backend failed to start!")
        print(backend_process.stdout.read().decode())
        cleanup()
        return

    print("       Backend is running!")

    # Start frontend
    print("\n[2/2] Starting Vite frontend on http://localhost:5173...")
    frontend_process = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=project_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    processes.append(frontend_process)

    # Wait a moment
    time.sleep(2)
    if frontend_process.poll() is not None:
        print("ERROR: Frontend failed to start!")
        print(frontend_process.stdout.read().decode())
        cleanup()
        return

    print("       Frontend is running!")

    # Print instructions
    print("\n" + "=" * 60)
    print("READY!")
    print("=" * 60)
    print("\n  Frontend:  http://localhost:5173")
    print("  Backend:   http://localhost:8000")
    print("  API Docs:  http://localhost:8000/docs")
    print("\nRequirements:")
    print("  - Ollama running on http://localhost:11434")
    print("  - Model 'llama3.2' or similar pulled")
    print("\nPress Ctrl+C to stop all servers.")
    print("=" * 60 + "\n")

    # Keep running
    try:
        while True:
            # Check if processes are still running
            for proc in processes:
                if proc.poll() is not None:
                    print(f"Process exited with code {proc.returncode}")
                    if proc.stdout:
                        print(proc.stdout.read().decode())
            time.sleep(1)
    except KeyboardInterrupt:
        cleanup()


if __name__ == "__main__":
    main()
