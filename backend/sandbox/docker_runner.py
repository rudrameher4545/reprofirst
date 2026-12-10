import os
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from backend.config import settings

try:
    import docker
    from docker.errors import DockerException
except ImportError:  # pragma: no cover
    docker = None  # type: ignore[assignment]
    DockerException = Exception  # type: ignore[assignment,misc]


@dataclass
class TestResult:
    __test__ = False
    exit_code: int
    passed: int = 0
    failed: int = 0
    errors: int = 0
    failing_tests: list[str] = field(default_factory=list)
    output: str = ""  # last ~150 lines
    collection_error: bool = False


def is_docker_available() -> bool:
    if docker is None:
        return False
    try:
        client = docker.from_env()
        client.ping()
        return True
    except Exception:
        return False


class Sandbox:
    """Isolated execution environment for running pytest safely on a copied repository.

    Supports two backends controlled by `SANDBOX_MODE`:
    - `docker`: Runs commands inside a Docker container with CPU/RAM/timeout limits
      and disables container networking immediately after dependency installation.
    - `local`: Runs commands inside a dedicated per-run virtual environment via
      subprocess with strict timeouts (useful when Docker Desktop is not running).
    - `auto` (default): Uses Docker when available, otherwise falls back to `local`.
    """

    def __init__(
        self,
        repo_path: Path,
        run_id: str | None = None,
        mode: str | None = None,
        runs_dir: Path | None = None,
    ) -> None:
        self.run_id = run_id or uuid.uuid4().hex[:8]
        base_runs = runs_dir or settings.runs_dir
        self.root = (base_runs / self.run_id).resolve()
        self.workspace = (self.root / "workspace").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            repo_path,
            self.workspace,
            ignore=shutil.ignore_patterns(
                ".venv", "__pycache__", "node_modules", ".pytest_cache", "*.egg-info"
            ),
        )

        requested_mode = (mode or settings.sandbox_mode).lower()
        if requested_mode == "docker":
            if not is_docker_available():
                raise RuntimeError(
                    "SANDBOX_MODE=docker requested, but Docker daemon is not reachable. "
                    "Start Docker Desktop or set SANDBOX_MODE=auto."
                )
            self.backend = "docker"
        elif requested_mode == "local":
            self.backend = "local"
        else:  # auto
            self.backend = "docker" if is_docker_available() else "local"

        self.client = docker.from_env() if self.backend == "docker" else None
        self.container = None
        self._venv_dir = self.root / ".sandbox_venv"
        self._venv_python = self._venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def start(self) -> None:
        if self.backend == "docker":
            assert self.client is not None
            self.container = self.client.containers.run(
                settings.sandbox_image,
                command="sleep infinity",
                detach=True,
                volumes={str(self.workspace): {"bind": "/work", "mode": "rw"}},
                working_dir="/work",
                mem_limit="1g",
                nano_cpus=2_000_000_000,
            )
        else:
            # Create lightweight isolated venv sharing system site-packages for fast offline pytest
            subprocess.run(
                [sys.executable, "-m", "venv", "--system-site-packages", str(self._venv_dir)],
                check=True,
                capture_output=True,
                text=True,
                timeout=settings.install_timeout,
            )

    def exec(self, cmd: str, timeout: int) -> tuple[int, str]:
        if self.backend == "docker":
            if not self.container:
                raise RuntimeError("Docker container not started")
            res = self.container.exec_run(["bash", "-lc", f"timeout {timeout} {cmd}"])
            return res.exit_code, res.output.decode(errors="replace")

        env = os.environ.copy()
        env["VIRTUAL_ENV"] = str(self._venv_dir)
        env["PATH"] = f"{self._venv_python.parent}{os.pathsep}{env.get('PATH', '')}"
        env["PYTHONPATH"] = str(self.workspace)
        try:
            proc = subprocess.run(
                ["bash", "-lc", cmd],
                cwd=str(self.workspace),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
        except subprocess.TimeoutExpired as exc:
            out = ""
            if exc.stdout:
                out += exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else exc.stdout
            if exc.stderr:
                out += exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr
            return 124, out + f"\n[Command timed out after {timeout}s]"

    def install(self) -> str:
        log = ""
        if self.backend == "docker":
            cmds = ["python -m pytest --version >/dev/null 2>&1 || pip install -q pytest"]
            if (self.workspace / "requirements.txt").exists():
                cmds.append("pip install -q -r requirements.txt")
            if (self.workspace / "pyproject.toml").exists() or (self.workspace / "setup.py").exists():
                cmds.append("pip install -q --no-build-isolation -e . || pip install -q -e .")
            for cmd in cmds:
                code, out = self.exec(cmd, settings.install_timeout)
                log += out
                if code != 0:
                    raise RuntimeError(f"Install failed: {cmd}\n{out[-2000:]}")
            # Disconnect bridge network so test execution has zero internet access
            try:
                assert self.client is not None
                self.client.networks.get("bridge").disconnect(self.container)
            except Exception:
                pass
            return log

        # Local sandbox: verify pytest is available, then install editable package if needed
        code, out = self.exec(f'"{self._venv_python}" -m pytest --version', settings.install_timeout)
        log += out
        if code != 0:
            code, out = self.exec(f'"{self._venv_python}" -m pip install -q pytest', settings.install_timeout)
            log += out
            if code != 0:
                raise RuntimeError(f"Failed to install pytest in local sandbox:\n{out[-2000:]}")

        if (self.workspace / "requirements.txt").exists():
            code, out = self.exec(
                f'"{self._venv_python}" -m pip install -q -r requirements.txt',
                settings.install_timeout,
            )
            log += out
            if code != 0:
                raise RuntimeError(f"Install failed (requirements.txt):\n{out[-2000:]}")

        if (self.workspace / "pyproject.toml").exists() or (self.workspace / "setup.py").exists():
            # --no-build-isolation avoids network access when setuptools is already installed
            code, out = self.exec(
                f'"{self._venv_python}" -m pip install -q --no-build-isolation --no-deps -e .',
                settings.install_timeout,
            )
            log += out
            if code != 0:
                # Fallback to standard editable install if build dependencies are needed
                code2, out2 = self.exec(
                    f'"{self._venv_python}" -m pip install -q -e .',
                    settings.install_timeout,
                )
                log += out2
                if code2 != 0:
                    # PYTHONPATH already points to workspace, so pure-Python packages still import cleanly
                    log += "\n[Note: editable install skipped; using PYTHONPATH=workspace]"
        return log

    def run_tests(self, target: str = "") -> TestResult:
        xml_filename = ".reprofirst_junit.xml"
        xml_path = self.workspace / xml_filename
        if xml_path.exists():
            xml_path.unlink()

        if self.backend == "docker":
            report_arg = f"/work/{xml_filename}"
            py_cmd = "python"
        else:
            report_arg = str(xml_path)
            py_cmd = f'"{self._venv_python}"'

        cmd = (
            f"{py_cmd} -m pytest {target} -q --tb=short -p no:cacheprovider "
            f"--junitxml={report_arg}"
        )
        code, out = self.exec(cmd, settings.test_timeout)
        result = TestResult(exit_code=code, output="\n".join(out.splitlines()[-150:]))
        # pytest exit codes: 0 pass, 1 fail, 2 interrupted/collection error, 4 usage, 5 no tests, 124 timeout
        result.collection_error = code in (2, 4, 5) or "ERROR collecting" in out

        if xml_path.exists():
            try:
                tree = ET.parse(xml_path)
                for case in tree.getroot().iter("testcase"):
                    name = f"{case.get('classname')}::{case.get('name')}"
                    if case.find("failure") is not None:
                        result.failed += 1
                        result.failing_tests.append(name)
                    elif case.find("error") is not None:
                        result.errors += 1
                        result.failing_tests.append(name)
                    elif case.find("skipped") is None:
                        result.passed += 1
            finally:
                xml_path.unlink(missing_ok=True)
        return result

    def stop(self) -> None:
        if self.container is not None:
            try:
                self.container.remove(force=True)
            except Exception:
                pass
            self.container = None
        if self._venv_dir.exists():
            shutil.rmtree(self._venv_dir, ignore_errors=True)
