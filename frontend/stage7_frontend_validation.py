"""
Static targeted validation for Stage 7 frontend storage panel integration.
"""

from pathlib import Path


def run_test(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'}")
    if details:
        print(f"  {details}")
    return bool(condition)


def validate_stage7():
    frontend = Path(__file__).resolve().parent
    modal = (frontend / "src" / "components" / "DynamicPanelModal.jsx").read_text(
        encoding="utf-8"
    )
    hook = (frontend / "src" / "hooks" / "useVoiceAssistant.js").read_text(
        encoding="utf-8"
    )
    css = (frontend / "src" / "index.css").read_text(encoding="utf-8")

    panel_types = (
        "storage_overview_panel",
        "drive_details_panel",
        "file_analysis_panel",
        "largest_files_panel",
        "largest_folders_panel",
        "applications_panel",
        "duplicates_panel",
        "recommendations_panel",
        "folder_hierarchy_panel",
    )

    tests = []
    tests.append(run_test(
        "All nine storage panel types are rendered",
        all(panel_type in modal for panel_type in panel_types),
    ))
    tests.append(run_test(
        "Storage panel loading state exists",
        "storage_loading" in modal and "storage-loading-state" in modal,
    ))
    tests.append(run_test(
        "Storage panel error state exists",
        "storage_error" in modal and "storage-error-state" in css,
    ))
    tests.append(run_test(
        "Pagination controls exist",
        "Show 10 more" in modal and "visibleCount" in modal,
    ))
    tests.append(run_test(
        "Existing storage API routes are integrated",
        all(route in hook for route in (
            "/api/storage/overview",
            "/api/storage/applications",
            "/api/storage/recommendations",
        )),
    ))
    tests.append(run_test(
        "Folder API routes remain explicit",
        "/api/filesystem/duplicates" in hook
        and "/api/filesystem/ranking" in hook
        and "/api/filesystem/info" in hook,
    ))
    tests.append(run_test(
        "Find Files UI remains blocked",
        "blocked: true" in (frontend / "src" / "components" / "FeatureCards.jsx").read_text(
            encoding="utf-8"
        ),
    ))
    tests.append(run_test(
        "Storage card opens the on-demand overview panel",
        "onOpenStorage" in (frontend / "src" / "components" / "FeatureCards.jsx").read_text(
            encoding="utf-8"
        )
        and "openStoragePanel" in (frontend / "src" / "App.jsx").read_text(
            encoding="utf-8"
        ),
    ))

    passed = sum(tests)
    failed = len(tests) - passed
    print("\nStage 7 frontend validation:")
    print(f"  Total: {len(tests)}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")

    return {
        "success": failed == 0,
        "total_tests": len(tests),
        "passed": passed,
        "failed": failed,
    }


if __name__ == "__main__":
    validate_stage7()
