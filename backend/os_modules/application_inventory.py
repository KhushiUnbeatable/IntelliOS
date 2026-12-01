"""
Read-only Windows installed application and game inventory.

Uses Windows uninstall registry metadata only. It does not execute uninstallers,
modify the registry, uninstall software, or estimate sizes without registry data.
"""

from __future__ import annotations

import platform
import time
from pathlib import Path


GAME_KEYWORDS = (
    "minecraft", "roblox", "valorant", "fortnite",
    "league of legends", "counter-strike", "call of duty",
    "gta", "battle.net", "gog galaxy",
)


def is_detectable_game(name, publisher=None, install_location=None):
    text = " ".join((
        name or "",
        publisher or "",
        install_location or "",
    )).lower()
    return any(keyword in text for keyword in GAME_KEYWORDS)


def _normalize_location(value):
    if not isinstance(value, str):
        return None
    value = value.strip().strip('"')
    if not value:
        return None
    return str(Path(value).expanduser()) if len(value) > 2 else value


def get_installed_applications(limit=500, include_games=True):
    """Enumerate Windows uninstall registry entries."""
    start_time = time.perf_counter()

    if isinstance(limit, bool) or not isinstance(limit, int):
        return {"success": False, "error": "limit must be an integer."}
    if limit < 1 or limit > 1000:
        return {"success": False, "error": "limit must be between 1 and 1000."}
    if not isinstance(include_games, bool):
        return {"success": False, "error": "include_games must be a boolean."}
    if platform.system() != "Windows":
        return {
            "success": False,
            "platform": platform.system(),
            "applications": [],
            "games": [],
            "error": "Installed application inventory is currently supported only on Windows.",
            "read_only": True,
        }

    try:
        import winreg
    except ImportError:
        return {
            "success": False,
            "platform": platform.system(),
            "applications": [],
            "games": [],
            "error": "Windows registry support is unavailable.",
            "read_only": True,
        }

    roots = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    )

    access_modes = [winreg.KEY_READ]
    if hasattr(winreg, "KEY_WOW64_64KEY"):
        access_modes.append(winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    if hasattr(winreg, "KEY_WOW64_32KEY"):
        access_modes.append(winreg.KEY_READ | winreg.KEY_WOW64_32KEY)

    applications = []
    seen = set()
    skipped_entries = 0

    for root_key, uninstall_path in roots:
        for access in access_modes:
            try:
                key = winreg.OpenKey(root_key, uninstall_path, 0, access)
            except OSError:
                continue

            try:
                index = 0
                while len(applications) < limit:
                    try:
                        subkey_name = winreg.EnumKey(key, index)
                    except OSError:
                        break
                    index += 1

                    try:
                        subkey = winreg.OpenKey(key, subkey_name, 0, access)
                        values = {}
                        try:
                            value_index = 0
                            while True:
                                try:
                                    name, value, value_type = winreg.EnumValue(subkey, value_index)
                                except OSError:
                                    break
                                value_index += 1
                                values[name] = value
                        finally:
                            winreg.CloseKey(subkey)
                    except OSError:
                        skipped_entries += 1
                        continue

                    display_name = values.get("DisplayName")
                    if not isinstance(display_name, str) or not display_name.strip():
                        continue

                    display_name = display_name.strip()
                    install_location = _normalize_location(values.get("InstallLocation"))
                    publisher = values.get("Publisher")
                    publisher = publisher.strip() if isinstance(publisher, str) else None
                    version = values.get("DisplayVersion")
                    version = version.strip() if isinstance(version, str) else None

                    estimated_kb = values.get("EstimatedSize")
                    size_bytes = None
                    size_mb = None
                    if isinstance(estimated_kb, int) and estimated_kb >= 0:
                        size_bytes = estimated_kb * 1024
                        size_mb = round(size_bytes / (1024 * 1024), 2)

                    dedupe_key = (display_name.lower(), (install_location or "").lower())
                    if dedupe_key in seen:
                        continue
                    seen.add(dedupe_key)

                    combined_text = " ".join((
                        display_name,
                        publisher or "",
                        install_location or "",
                    )).lower()
                    is_game = include_games and is_detectable_game(
                        display_name,
                        publisher,
                        install_location,
                    )

                    applications.append({
                        "name": display_name,
                        "publisher": publisher,
                        "version": version,
                        "install_location": install_location,
                        "size_bytes": size_bytes,
                        "size_mb": size_mb,
                        "size_source": "EstimatedSize registry value (KB)" if size_bytes is not None else None,
                        "is_game": is_game,
                    })
            finally:
                winreg.CloseKey(key)

    applications.sort(
        key=lambda item: (
            item["size_bytes"] is None,
            -(item["size_bytes"] or 0),
            item["name"].lower(),
        )
    )

    games = [item for item in applications if item["is_game"]]

    return {
        "success": True,
        "platform": platform.system(),
        "applications": applications,
        "application_count": len(applications),
        "games": games,
        "game_count": len(games),
        "limit": limit,
        "limit_reached": len(applications) >= limit,
        "skipped_entries": skipped_entries,
        "execution_time_seconds": round(time.perf_counter() - start_time, 3),
        "read_only": True,
        "action_taken": "Read-only registry inventory. No applications were installed or uninstalled.",
    }


def get_installed_games(limit=500):
    """No-argument conversational wrapper for the read-only game inventory."""
    return get_installed_applications(limit=limit, include_games=True)


if __name__ == "__main__":
    result = get_installed_applications(limit=100)
    print(result)
