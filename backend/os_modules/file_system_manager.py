
import time
from pathlib import Path

from backend.os_modules.file_system_info import get_file_system_info
from backend.os_modules.file_size_analysis import analyze_folder_size
from backend.os_modules.file_search import search_files
from backend.os_modules.file_extension_analysis import analyze_file_extensions
from backend.os_modules.duplicate_detection import detect_duplicate_files
from backend.os_modules.junk_detection import detect_junk_files


def _run_section(function, *args, **kwargs):
    """
    Safely execute one file-system analysis module.
    No file modification is performed.
    """
    try:
        result = function(*args, **kwargs)

        if isinstance(result, dict):
            return result

        return {
            "success": True,
            "data": result
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }


def get_file_system_management_report(
    folder_path,
    search_query=None,
    search_extension=".py",
    search_limit=20,
    top_extensions=10,
    junk_result_limit=50
):
    """
    Integrates all IntelliOS file-system analysis modules.

    This function is strictly read-only.
    It does not delete, move, quarantine or modify files.
    """

    start_time = time.perf_counter()

    folder = Path(folder_path).expanduser()

    if not folder.exists():
        return {
            "success": False,
            "error": "Specified folder does not exist.",
            "folder_path": str(folder)
        }

    if not folder.is_dir():
        return {
            "success": False,
            "error": "Specified path is not a directory.",
            "folder_path": str(folder)
        }

    report = {
        "folder_path": str(folder.resolve()),

        "file_system_info": _run_section(
            get_file_system_info,
            str(folder)
        ),

        "folder_size_analysis": _run_section(
            analyze_folder_size,
            str(folder)
        ),

        "file_search": _run_section(
            search_files,
            str(folder),
            query=search_query,
            extension=search_extension,
            limit=search_limit
        ),

        "extension_analysis": _run_section(
            analyze_file_extensions,
            str(folder),
            top_limit=top_extensions
        ),

        "duplicate_detection": _run_section(
            detect_duplicate_files,
            str(folder)
        ),

        "junk_detection": _run_section(
            detect_junk_files,
            str(folder),
            result_limit=junk_result_limit
        )
    }

    section_names = [
        "file_system_info",
        "folder_size_analysis",
        "file_search",
        "extension_analysis",
        "duplicate_detection",
        "junk_detection"
    ]

    failed_sections = [
        name
        for name in section_names
        if report[name].get("success") is False
    ]

    report["failed_sections"] = failed_sections
    report["successful_sections"] = (
        len(section_names) - len(failed_sections)
    )
    report["total_sections"] = len(section_names)
    report["execution_time_seconds"] = round(
        time.perf_counter() - start_time, 3
    )

    report["success"] = len(failed_sections) == 0

    report["action_taken"] = (
        "No files or folders were modified, moved, "
        "quarantined or deleted."
    )

    return report


if __name__ == "__main__":

    project_folder = Path(__file__).resolve().parents[2]

    print("\n========== INTELLIOS FILE SYSTEM MANAGER ==========")

    result = get_file_system_management_report(
        folder_path=project_folder,
        search_query=None,
        search_extension=".py",
        search_limit=20,
        top_extensions=10,
        junk_result_limit=50
    )

    print("\nOverall Success:", result.get("success"))
    print("Folder:", result.get("folder_path"))

    print("\nSuccessful Sections:",
          result.get("successful_sections"))

    print("Total Sections:", result.get("total_sections"))

    print("Failed Sections:", result.get("failed_sections"))

    print("\nIndividual Module Status:")

    section_names = [
        "file_system_info",
        "folder_size_analysis",
        "file_search",
        "extension_analysis",
        "duplicate_detection",
        "junk_detection"
    ]

    for name in section_names:
        section = result.get(name, {})
        status = section.get("success", "Completed")
        print(f"{name}: {status}")

    print(
        "\nExecution Time:",
        result.get("execution_time_seconds"),
        "seconds"
    )

    print("\nAction Taken:", result.get("action_taken"))

    print("\n========== FILE SYSTEM INTEGRATION COMPLETED ==========")
