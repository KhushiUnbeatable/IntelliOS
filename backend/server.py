"""
IntelliOS - Desktop Companion Web Server

Serves the cyberpunk companion UI and handles REST endpoints for:
- Live system metrics (CPU, RAM, Disk, Top Apps)
- Voice interaction (Whisper STT -> Pipeline -> Windows SAPI TTS)
- Typed command interaction with contextual follow-ups
- Dynamic UI panel telemetry
- Animated Orb synchronization
"""

import json
import os
import sys
import time
import io
import wave
import psutil
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
FRONTEND_BUILD_DIR = FRONTEND_DIR / "dist"
STATIC_DIR = (
    FRONTEND_BUILD_DIR
    if (FRONTEND_BUILD_DIR / "index.html").is_file()
    else FRONTEND_DIR
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.intelligence.unified_voice_pipeline import pipeline, OrbState
from backend.intelligence.tts_engine import speak_text
from backend.os_modules.cpu_monitor import get_cpu_info
from backend.os_modules.memory_analysis import get_memory_analysis
from backend.os_modules.disk_monitor import get_disk_info
from backend.os_modules.process_manager import get_top_resource_consumers
from backend.os_modules.storage_inventory import get_storage_inventory
from backend.os_modules.folder_metadata_analysis import analyze_folder_metadata
from backend.os_modules.file_ranking_analysis import analyze_file_ranking
from backend.os_modules.duplicate_detection import detect_duplicate_files
from backend.os_modules.application_inventory import get_installed_applications
from backend.os_modules.storage_recommendations import generate_storage_report
from backend.os_modules.filesystem_navigation import (
    browse_directory,
    get_approved_roots,
)


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class IntelliOSRequestHandler(SimpleHTTPRequestHandler):
    LOCAL_UI_ORIGINS = {
        "http://127.0.0.1:8080",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def _is_path_data_request(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/filesystem/"):
            return True
        return (
            parsed.path in ("/api/storage/recommendations", "/api/storage/report")
            and bool(parse_qs(parsed.query).get("path", [""])[0].strip())
        )

    def _has_trusted_local_origin(self):
        origin = self.headers.get("Origin")
        return not origin or origin in self.LOCAL_UI_ORIGINS

    def end_headers(self):
        # Path-bearing filesystem responses are available only to the local UI.
        if self._is_path_data_request():
            origin = self.headers.get("Origin")
            if origin in self.LOCAL_UI_ORIGINS:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
        else:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def send_json(self, status_code: int, data: dict):
        response_bytes = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if self._is_path_data_request() and not self._has_trusted_local_origin():
            self.send_json(403, {
                "success": False,
                "error": "Cross-origin access to filesystem path data is not allowed.",
            })
            return

        if path == "/api/status":
            self.send_json(200, {
                "status": "online",
                "orb_state": pipeline.orb_state,
                "platform": "Windows"
            })
            return

        elif path == "/api/metrics":
            # Real-time metrics for the right sidebar
            try:
                cpu = psutil.cpu_percent(interval=None)
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage("C:\\")
                net_io = psutil.net_io_counters()

                # Get top 3 memory processes
                top_procs = []
                for p in psutil.process_iter(['name', 'memory_info']):
                    try:
                        mem_mb = round(p.info['memory_info'].rss / (1024 * 1024))
                        if mem_mb > 50:
                            top_procs.append({
                                "name": p.info['name'],
                                "memory_mb": mem_mb
                            })
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                top_procs.sort(key=lambda x: x["memory_mb"], reverse=True)
                top_apps = top_procs[:3]

                self.send_json(200, {
                    "success": True,
                    "cpu_percent": round(cpu, 1),
                    "ram_percent": round(mem.percent, 1),
                    "ram_available_gb": round(mem.available / (1024**3), 1),
                    "disk_percent": round(disk.percent, 1),
                    "net_bytes_sent": net_io.bytes_sent,
                    "net_bytes_recv": net_io.bytes_recv,
                    "top_apps": top_apps
                })
            except Exception as e:
                self.send_json(500, {"success": False, "error": str(e)})
            return

        elif path == "/api/orb":
            self.send_json(200, {
                "orb_state": pipeline.orb_state
            })
            return

        elif path in ("/api/storage/drives", "/api/storage/overview"):
            try:
                result = get_storage_inventory()
                status_code = 200 if result["success"] else 503
                self.send_json(status_code, result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True
                })
            return

        elif path in ("/api/storage/applications", "/api/storage/games"):
            try:
                query = parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["500"])[0])
                except ValueError:
                    self.send_json(400, {
                        "success": False,
                        "error": "limit must be an integer.",
                    })
                    return

                result = get_installed_applications(
                    limit=limit,
                    include_games=True,
                )

                if path == "/api/storage/games" and result["success"]:
                    result = {
                        **result,
                        "applications": result["games"],
                        "application_count": result["game_count"],
                        "limit_reached": result["limit_reached"],
                    }

                status_code = 200 if result["success"] else 503
                self.send_json(status_code, result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True,
                })
            return

        elif path in ("/api/storage/recommendations", "/api/storage/report"):
            try:
                query = parse_qs(parsed.query)
                folder_path = (query.get("path", [""])[0]).strip() or None

                try:
                    large_file_threshold_bytes = int(query.get(
                        "large_file_threshold_bytes",
                        [str(1024 * 1024 * 1024)],
                    )[0])
                    heavy_folder_threshold_bytes = int(query.get(
                        "heavy_folder_threshold_bytes",
                        [str(1024 * 1024 * 1024)],
                    )[0])
                    result_limit = int(query.get("limit", ["20"])[0])
                    max_items = int(query.get("max_items", ["10000"])[0])
                    max_duplicate_files = int(query.get("max_duplicate_files", ["5000"])[0])
                except ValueError:
                    self.send_json(400, {
                        "success": False,
                        "error": "Storage report numeric parameters must be integers.",
                    })
                    return

                result = generate_storage_report(
                    folder_path=folder_path,
                    large_file_threshold_bytes=large_file_threshold_bytes,
                    heavy_folder_threshold_bytes=heavy_folder_threshold_bytes,
                    result_limit=result_limit,
                    max_items=max_items,
                    max_duplicate_files=max_duplicate_files,
                    allowed_roots=get_approved_roots() if folder_path else None,
                )
                self.send_json(200 if result["success"] else 400, result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True,
                })
            return

        elif path == "/api/filesystem/browse":
            query = parse_qs(parsed.query)
            folder_path = (query.get("path", [""])[0]).strip()
            try:
                limit = int(query.get("limit", [str(50)])[0])
                offset = int(query.get("offset", ["0"])[0])
            except ValueError:
                self.send_json(400, {
                    "success": False,
                    "error": "limit and offset must be integers.",
                })
                return

            folders_only_value = query.get("folders_only", ["false"])[0].lower()
            if folders_only_value not in ("true", "false", "1", "0"):
                self.send_json(400, {
                    "success": False,
                    "error": "folders_only must be true or false.",
                })
                return

            result = browse_directory(
                folder_path,
                allowed_roots=get_approved_roots(),
                offset=offset,
                limit=limit,
                folders_only=folders_only_value in ("true", "1"),
            )
            if result["success"]:
                status_code = 200
            elif result.get("error_code") == "not_found":
                status_code = 404
            elif result.get("error_code") in ("permission_denied", "outside_allowed_roots", "unsafe_reparse_point"):
                status_code = 403
            else:
                status_code = 400
            self.send_json(status_code, result)
            return

        elif path == "/api/filesystem/info":
            try:
                query = parse_qs(parsed.query)
                folder_path = (query.get("path", [""])[0]).strip()
                allowed_roots = get_approved_roots()
                try:
                    max_depth = int(query.get("max_depth", ["3"])[0])
                    max_items = int(query.get("max_items", ["5000"])[0])
                    max_execution_seconds = float(query.get("max_execution_seconds", ["5"])[0])
                except ValueError:
                    self.send_json(400, {
                        "success": False,
                        "error": "max_depth and max_items must be integers; max_execution_seconds must be numeric.",
                    })
                    return

                result = analyze_folder_metadata(
                    folder_path,
                    allowed_roots=allowed_roots,
                    max_depth=max_depth,
                    max_items=max_items,
                    max_execution_seconds=max_execution_seconds,
                )
                status_code = 200 if result["success"] else (
                    403 if result.get("error_code") in (
                        "outside_allowed_roots",
                        "unsafe_reparse_point",
                        "permission_denied",
                    ) else 400
                )
                self.send_json(status_code, result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True,
                })
            return

        elif path == "/api/filesystem/ranking":
            try:
                query = parse_qs(parsed.query)
                folder_path = (query.get("path", [""])[0]).strip()
                allowed_roots = get_approved_roots()

                try:
                    result_limit = int(query.get("limit", ["20"])[0])
                    max_items = int(query.get("max_items", ["10000"])[0])
                except ValueError:
                    self.send_json(400, {"success": False, "error": "limit and max_items must be integers."})
                    return

                result = analyze_file_ranking(
                    folder_path,
                    allowed_roots=allowed_roots,
                    result_limit=result_limit,
                    max_items=max_items,
                )
                self.send_json(200 if result["success"] else (
                    403 if result.get("error_code") in (
                        "outside_allowed_roots",
                        "unsafe_reparse_point",
                        "permission_denied",
                    ) else 400
                ), result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True,
                })
            return

        elif path == "/api/filesystem/duplicates":
            try:
                query = parse_qs(parsed.query)
                folder_path = (query.get("path", [""])[0]).strip()
                allowed_roots = get_approved_roots()

                try:
                    max_files = int(query.get("max_files", ["10000"])[0])
                except ValueError:
                    self.send_json(400, {"success": False, "error": "max_files must be an integer."})
                    return
                try:
                    max_total_bytes = int(query.get("max_total_bytes", [str(1024 * 1024 * 1024)])[0])
                    max_execution_seconds = float(query.get("max_execution_seconds", ["30"])[0])
                except ValueError:
                    self.send_json(400, {
                        "success": False,
                        "error": "max_total_bytes must be an integer and max_execution_seconds must be numeric."
                    })
                    return

                duplicate_result = detect_duplicate_files(
                    folder_path,
                    max_files=max_files,
                    allowed_roots=allowed_roots,
                    max_total_bytes=max_total_bytes,
                    max_execution_seconds=max_execution_seconds,
                )
                if not duplicate_result["success"]:
                    self.send_json(400, duplicate_result)
                    return
                self.send_json(200, duplicate_result)
            except Exception as error:
                self.send_json(500, {
                    "success": False,
                    "error": f"{type(error).__name__}: {error}",
                    "read_only": True,
                })
            return

        # Serve frontend files
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        if path == "/api/command":
            # Text command or transcribed voice text
            try:
                payload = json.loads(body.decode("utf-8")) if body else {}
                query = payload.get("query", "").strip()
                speak = payload.get("speak_aloud", True)

                if not query:
                    self.send_json(400, {"success": False, "error": "Empty query."})
                    return

                # Process through unified pipeline
                result = pipeline.process_command(
                    user_input=query,
                    speak_aloud=speak,
                    source="typed"
                )
                self.send_json(200, result)

            except Exception as error:
                self.send_json(500, {"success": False, "error": str(error)})
            return

        elif path == "/api/voice/process_audio":
            # User uploaded WAV audio from microphone
            try:
                pipeline.set_orb_state(OrbState.THINKING, "Transcribing audio...")
                # Read WAV audio
                with wave.open(io.BytesIO(body), "rb") as wf:
                    sr = wf.getframerate()
                    frames = wf.readframes(wf.getnframes())
                    import array
                    samples = array.array("h", frames)
                    waveform = [s / 32768.0 for s in samples]

                recognized_text = pipeline.transcribe(waveform, sr)

                if not recognized_text:
                    pipeline.set_orb_state(OrbState.READY)
                    self.send_json(200, {
                        "success": False,
                        "user_input": "",
                        "response": "No speech recognized. Please speak clearly.",
                        "dynamic_panel": None
                    })
                    return

                # Execute recognized speech through unified pipeline
                result = pipeline.process_command(
                    user_input=recognized_text,
                    speak_aloud=True,
                    source="voice"
                )
                self.send_json(200, result)

            except Exception as error:
                pipeline.set_orb_state(OrbState.READY)
                self.send_json(500, {"success": False, "error": str(error)})
            return

        elif path == "/api/orb/state":
            try:
                payload = json.loads(body.decode("utf-8")) if body else {}
                new_state = payload.get("state", OrbState.READY)
                pipeline.set_orb_state(new_state)
                self.send_json(200, {"success": True, "orb_state": new_state})
            except Exception as e:
                self.send_json(500, {"success": False, "error": str(e)})
            return

        self.send_json(404, {"error": "Endpoint not found."})


def run_server(port: int = 8080):
    server_address = ("127.0.0.1", port)
    httpd = ThreadedHTTPServer(server_address, IntelliOSRequestHandler)
    print(f"IntelliOS Companion Server running at http://127.0.0.1:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down IntelliOS server...")
        httpd.server_close()


if __name__ == "__main__":
    run_server()
