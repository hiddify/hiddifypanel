import os
import re
import subprocess
import threading

from loguru import logger
from strenum import StrEnum

# Strict allow-lists to prevent shell/argument injection when values are
# forwarded as arguments to the privileged commander.py script.
_SAFE_URL_RE = re.compile(r"^[A-Za-z0-9_\-./?=&%:#]+$")
_SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_SAFE_DOMAIN_RE = re.compile(r"^[A-Za-z0-9*_\-.]+$")


class Command(StrEnum):
    apply = "apply"
    install = "install"
    # reinstall = 'reinstall'
    update = "update"
    status = "status"
    restart_services = "restart-services"
    temporary_access = "temporary-access"
    update_usage = "update-usage"
    port_owner = "port-owner"
    apply_users = "apply-users"
    update_wg_usage = "update-wg-usage"
    clear_log = "clear-log"


def commander(command: Command, run_in_background=True, **kwargs: str | int) -> str | None:
    """
    Run the commander based on the given command type.
    Args:
        command: The type of command to run.
        run_in_background: Whether to run the command in the background.
        **kwargs: Additional arguments to pass to the commander. Accepts the following:
                  port for the temporary-access command.
    """
    base_cmd: list[str] = ["sudo", os.path.join(os.environ["HIDDIFY_CONFIG_PATH"], "scripts/common/commander.py")]
    logger.info(f"commander {command} called with kwargs: {kwargs}")
    if command == Command.apply:
        base_cmd.append("apply")
    elif command == Command.install:
        base_cmd.append("install")
    elif command == Command.update:
        base_cmd.append("update")
    elif command == Command.status:
        base_cmd.append("status")
    elif command == Command.restart_services:
        base_cmd.append("restart-services")
    elif command == Command.apply_users:
        base_cmd.append("apply-users")
        if kwargs.get("domain"):
            base_cmd.append("--domain")
        elif kwargs.get("users_only"):
            base_cmd.append("--users-only")
    elif command == Command.temporary_access:
        port = str(kwargs.get("port"))
        if not port or not port.isnumeric():
            raise Exception("Invalid input passed to the run_commander function for temporary-access command")

        base_cmd.append("temporary-access")
        base_cmd.extend(["--port", port])
    elif command == Command.update_usage:
        base_cmd.append("update-usage")
    elif command == Command.clear_log:
        name = str(kwargs.get("name") or "")
        if not name or name != os.path.basename(name):
            raise ValueError("Invalid log name for the clear-log command")
        base_cmd.extend(["clear-log", "--name", name])
    elif command == Command.port_owner:
        port = str(kwargs.get("port"))
        if not port.isnumeric():
            raise Exception("Invalid input passed to the run_commander function for port-owner command")
        base_cmd.extend(["port-owner", "--port", port])
    elif command == Command.update_wg_usage:
        base_cmd.append("update-wg-usage")
    else:
        raise Exception("WTF is happening!")
    if run_in_background:
        t = threading.Thread(target=cmd_in_back, args=(base_cmd,), daemon=True)
        t.start()
    else:
        out = subprocess.check_output(base_cmd, cwd=str(os.environ["HIDDIFY_CONFIG_PATH"])).decode()
        logger.info(f"commander {command} output: {_log_preview(out) if command == Command.update_wg_usage else out}")
        return out


def _log_preview(out: str, limit: int = 200) -> str:
    """update-wg-usage's output as the log keeps it: its start only. It runs every minute and prints every WireGuard
    peer's key and counters, which grew the panel's log by megabytes a day. Other commands keep their whole output."""
    out = out.strip()
    return out if len(out) <= limit else f"{out[:limit]}… ({len(out)} characters)"


def cmd_in_back(cmd):
    p = subprocess.Popen(cmd, cwd=str(os.environ["HIDDIFY_CONFIG_PATH"]), start_new_session=True)
    p.wait()
    if p.stdout:
        logger.info(f"commander {cmd} output: {p.stdout.read().decode()}")
    if p.stderr:
        logger.info(f"commander {cmd} error: {p.stderr.read().decode()}")
    logger.info(f"commander {cmd} exited with code: {p.returncode}")
