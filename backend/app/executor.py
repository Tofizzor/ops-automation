import queue
import shlex
import subprocess
import sys
import threading
from collections.abc import Generator
from pathlib import Path


def _split_args(arguments: str | list[str] | None) -> list[str]:
    if arguments is None:
        return []
    if isinstance(arguments, list):
        return [str(a) for a in arguments]
    stripped = arguments.strip()
    if not stripped:
        return []
    if sys.platform == "win32":
        return shlex.split(stripped, posix=False)
    return shlex.split(stripped)


def build_command(script_path: Path, arguments: str | list[str] | None) -> list[str]:
    args = _split_args(arguments)
    suffix = script_path.suffix.lower()

    if suffix == ".py":
        return [sys.executable, str(script_path), *args]
    if suffix == ".ps1":
        return [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            *args,
        ]
    if suffix in {".bat", ".cmd"}:
        return ["cmd", "/c", str(script_path), *args]
    if suffix == ".sh":
        return ["bash", str(script_path), *args]
    if suffix == ".pl":
        return ["perl", str(script_path), *args]

    return [str(script_path), *args]


def execute_script(script_path: str, arguments: str | list[str] | None = None) -> dict:
    path = Path(script_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Script not found: {path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {path}")

    command = build_command(path, arguments)
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=path.parent,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("Script timed out after 120 seconds") from exc

    return {
        "command": command,
        "exit_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def stream_script(
    script_path: str,
    arguments: str | list[str] | None = None,
    timeout: int = 120,
) -> Generator[tuple[str, str], None, dict]:
    """Run a script and yield ``(stream, chunk)`` tuples as output arrives.

    Each ``stream`` value is ``"stdout"`` or ``"stderr"``.  After the process
    finishes the generator's return value (accessible via ``StopIteration.value``
    or by catching it in a ``for`` loop with ``send``/``throw``) is a dict with
    keys ``exit_code``, ``stdout``, and ``stderr``.

    The subprocess writes to a pipe; this function reads it line-by-line so the
    caller can forward chunks in real time.  The combined stdout/stderr are also
    accumulated so the caller can include them in the final ``action_result``.
    """
    path = Path(script_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Script not found: {path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {path}")

    command = build_command(path, arguments)

    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=path.parent,
    ) as proc:
        stdout_lines: list[str] = []
        stderr_lines: list[str] = []

        # On Windows ``select`` does not work on pipes, so we use threads to
        # read stdout and stderr concurrently and push lines into a queue.
        line_queue: queue.Queue[tuple[str, str] | None] = queue.Queue()

        def _reader(stream, label: str) -> None:
            try:
                for line in stream:
                    line_queue.put((label, line))
            finally:
                line_queue.put(None)

        t_out = threading.Thread(target=_reader, args=(proc.stdout, "stdout"), daemon=True)
        t_err = threading.Thread(target=_reader, args=(proc.stderr, "stderr"), daemon=True)
        t_out.start()
        t_err.start()

        done_count = 0
        while done_count < 2:
            try:
                item = line_queue.get(timeout=timeout)
            except queue.Empty:
                proc.kill()
                raise TimeoutError(f"Script timed out after {timeout} seconds")

            if item is None:
                done_count += 1
                continue

            stream_name, chunk = item
            if stream_name == "stdout":
                stdout_lines.append(chunk)
            else:
                stderr_lines.append(chunk)
            yield stream_name, chunk

        t_out.join()
        t_err.join()
        proc.wait()

    return {
        "exit_code": proc.returncode,
        "stdout": "".join(stdout_lines),
        "stderr": "".join(stderr_lines),
    }
