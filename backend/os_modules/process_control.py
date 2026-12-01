
import os
import sys
import time
import subprocess

import psutil


PROTECTED_PROCESSES = {
    "system",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "dwm.exe",
    "explorer.exe"
}


def validate_process(pid):

    try:
        pid = int(pid)

        if pid <= 4:
            return None, "System process PID is protected."

        if pid == os.getpid():
            return None, "IntelliOS cannot control its own process."

        process = psutil.Process(pid)

        if not process.is_running():
            return None, "Process is not running."

        name = process.name().lower()

        if name in PROTECTED_PROCESSES:
            return None, "This Windows process is protected."

        current_process = psutil.Process()

        protected_pids = {
            current_process.pid
        }

        protected_pids.update(
            parent.pid for parent in current_process.parents()
        )

        if pid in protected_pids:
            return None, "IntelliOS parent process is protected."

        current_username = current_process.username()
        target_username = process.username()

        if target_username != current_username:
            return None, "Process belongs to another user."

        return process, None

    except ValueError:
        return None, "Invalid PID."

    except psutil.NoSuchProcess:
        return None, "Process does not exist."

    except psutil.AccessDenied:
        return None, "Access denied."

    except psutil.Error as error:
        return None, str(error)


def suspend_process(pid, confirm=False):

    if confirm is not True:
        return {
            "success": False,
            "message": "Explicit confirmation required."
        }

    process, error = validate_process(pid)

    if error:
        return {"success": False, "message": error}

    try:
        process.suspend()

        return {
            "success": True,
            "action": "suspend",
            "pid": process.pid,
            "name": process.name(),
            "message": "Process suspended successfully."
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process no longer exists."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Permission denied."
        }

    except psutil.Error as error:
        return {
            "success": False,
            "message": str(error)
        }


def resume_process(pid, confirm=False):

    if confirm is not True:
        return {
            "success": False,
            "message": "Explicit confirmation required."
        }

    process, error = validate_process(pid)

    if error:
        return {"success": False, "message": error}

    try:
        process.resume()

        return {
            "success": True,
            "action": "resume",
            "pid": process.pid,
            "name": process.name(),
            "message": "Resume command executed successfully."
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process no longer exists."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Permission denied."
        }

    except psutil.Error as error:
        return {
            "success": False,
            "message": str(error)
        }


def get_termination_preview(pid):

    process, error = validate_process(pid)

    if error:
        return {"success": False, "message": error}

    try:
        # Initial version: only IntelliOS direct child processes.
        if process.ppid() != os.getpid():
            return {
                "success": False,
                "message": "Only IntelliOS-created child processes can be terminated."
            }

        return {
            "success": True,
            "pid": process.pid,
            "name": process.name(),
            "create_time": process.create_time(),
            "message": "Termination preview generated. No action performed."
        }

    except psutil.Error as error:
        return {"success": False, "message": str(error)}


def terminate_process(pid, expected_create_time, confirmation_text):

    if confirmation_text != f"TERMINATE {pid}":
        return {
            "success": False,
            "message": "Exact termination confirmation required."
        }

    process, error = validate_process(pid)

    if error:
        return {"success": False, "message": error}

    try:
        # Recheck ownership and process identity after confirmation.
        if process.ppid() != os.getpid():
            return {
                "success": False,
                "message": "Process is not an IntelliOS direct child."
            }

        if not process.is_running():
            return {
                "success": False,
                "message": "Process is no longer running."
            }

        actual_create_time = process.create_time()

        if abs(actual_create_time - expected_create_time) > 0.001:
            return {
                "success": False,
                "message": "Process identity changed. Termination cancelled."
            }

        process_name = process.name()

        # On Windows, terminate() is forceful termination.
        process.terminate()

        try:
            exit_code = process.wait(timeout=3)

            return {
                "success": True,
                "action": "terminate",
                "pid": int(pid),
                "name": process_name,
                "exit_code": exit_code,
                "message": "Child process terminated."
            }

        except psutil.TimeoutExpired:
            return {
                "success": False,
                "message": "Process did not exit within timeout. No force-kill fallback used."
            }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process no longer exists."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Permission denied."
        }

    except psutil.Error as error:
        return {
            "success": False,
            "message": str(error)
        }


if __name__ == "__main__":

    print("\n===== INTELLIOS PROCESS CONTROL TEST =====")

    print("\n--- Confirmation Safety Test ---")
    print(suspend_process(os.getpid()))

    print("\n--- Self Protection Test ---")
    print(suspend_process(os.getpid(), confirm=True))

    print("\n--- Safe Child Process Test ---")

    child = subprocess.Popen([
        sys.executable,
        "-c",
        "import time; time.sleep(3)"
    ])

    try:
        print("Test Child PID:", child.pid)

        time.sleep(0.3)

        suspend_result = suspend_process(
            child.pid,
            confirm=True
        )
        print("Suspend Result:", suspend_result)

        if suspend_result["success"]:
            time.sleep(0.5)

            resume_result = resume_process(
                child.pid,
                confirm=True
            )
            print("Resume Result:", resume_result)

        child.wait(timeout=5)
        print("Test child exited naturally.")

    finally:
        if child.poll() is not None:
            print("Test child cleanup verified.")

    print("\n--- Termination Safety Test ---")

    # Create a separate child process specifically for termination testing.
    termination_child = subprocess.Popen([
        sys.executable,
        "-c",
        "import time; time.sleep(60)"
    ])

    try:
        time.sleep(0.3)

        preview = get_termination_preview(
            termination_child.pid
        )

        print("Termination Preview:", preview)

        if preview["success"]:

            print("\nNo termination action has happened yet.")
            print(
                "To approve this test process only, type:",
                f"TERMINATE {termination_child.pid}"
            )

            confirmation = input("Confirmation: ").strip()

            result = terminate_process(
                termination_child.pid,
                preview["create_time"],
                confirmation
            )

            print("Termination Result:", result)

        else:
            print("Termination Preview Rejected:", preview)

    finally:
        # Safety cleanup: do not force-kill anything.
        if termination_child.poll() is not None:
            print("Termination test child cleanup verified.")
        else:
            print(
                "Test child is still running. "
                "No automatic force-kill was performed."
            )

    print("\n===== PROCESS CONTROL TEST COMPLETED =====")
