"""Where commands run. LocalSandbox copies the task environment into a temp dir;
DockerSandbox builds the task's Dockerfile and runs commands inside the container."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Result:
    exit_code: int
    output: str


class LocalSandbox:
    """Fast and dependency-free. Use it for validating tasks and offline demos, not for untrusted agents."""

    def __init__(self, task_dir: Path):
        self.root = Path(tempfile.mkdtemp(prefix="bench-"))
        for item in (task_dir / "environment").iterdir():
            if item.is_dir():
                shutil.copytree(item, self.root / item.name)
        self.workdir = self.root

    def run(self, cmd: str, timeout: int = 60) -> Result:
        try:
            p = subprocess.run(["bash", "-lc", cmd], cwd=self.root, capture_output=True, text=True, timeout=timeout)
            return Result(p.returncode, (p.stdout + p.stderr)[-20_000:])
        except subprocess.TimeoutExpired:
            return Result(124, f"command timed out after {timeout}s")

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


class DockerSandbox:
    """Isolated: each run gets a fresh container with networking off."""

    def __init__(self, task_dir: Path):
        self.image = f"bench-{task_dir.name}:latest"
        subprocess.run(["docker", "build", "-q", "-t", self.image, str(task_dir / "environment")], check=True)
        self.name = f"bench-{uuid.uuid4().hex[:8]}"
        subprocess.run(["docker", "run", "-d", "--network", "none", "--name", self.name, self.image,
                        "sleep", "infinity"], check=True, capture_output=True)
        self.workdir = Path("/app")

    def run(self, cmd: str, timeout: int = 60) -> Result:
        try:
            p = subprocess.run(["docker", "exec", "-w", "/app", self.name, "bash", "-lc", cmd],
                               capture_output=True, text=True, timeout=timeout)
            return Result(p.returncode, (p.stdout + p.stderr)[-20_000:])
        except subprocess.TimeoutExpired:
            return Result(124, f"command timed out after {timeout}s")

    def copy_out(self, dest: Path) -> Path:
        subprocess.run(["docker", "cp", f"{self.name}:/app/.", str(dest)], check=True)
        return dest

    def close(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
