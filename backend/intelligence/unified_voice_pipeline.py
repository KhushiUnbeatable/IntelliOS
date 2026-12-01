"""
IntelliOS - Unified Low-Latency Voice and Intelligence Pipeline

Unifies Speech-to-Text (Sherpa-ONNX Whisper), OS command execution,
conversation context, dynamic UI panel generation, and Windows SAPI TTS.
Maintains persistent conversation context across voice and typed interactions.
"""

import time
import threading
from typing import Optional, Dict, Any, Callable

from backend.intelligence.voice_stt_test import load_recognizer, transcribe_audio
from backend.intelligence.tts_engine import speak_text
from backend.intelligence.conversation_context import conversation_context
from backend.intelligence.conversation_manager import understand_user_input
from backend.intelligence.command_router import route_command, get_available_commands
from backend.intelligence.command_executor import execute_command
from backend.intelligence.response_generator import generate_response
from backend.intelligence.followup_response_generator import (
    generate_resource_consumer_response,
    generate_followup_response,
    generate_process_explanation_response
)
from backend.intelligence.text_command import (
    is_ambiguous_followup,
    determine_resource_type,
    get_top_process_pid,
    execute_deep_process_inspection,
    FRESH_COMMANDS
)


class OrbState:
    READY = "ready"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


class UnifiedVoicePipeline:
    """
    Central coordinator for two-way voice interaction, OS intelligence,
    dynamic UI panels, and conversation memory.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._recognizer = None
        self._orb_state = OrbState.READY
        self._orb_subscribers = []
        self._state_lock = threading.Lock()
        self._initialized = True

    # ------------------------------------------------------------------
    # 1. ORB STATE MANAGEMENT
    # ------------------------------------------------------------------

    @property
    def orb_state(self) -> str:
        with self._state_lock:
            return self._orb_state

    def set_orb_state(self, new_state: str, details: Optional[str] = None):
        """Update orb state and notify any active listeners."""
        with self._state_lock:
            self._orb_state = new_state

        for callback in self._orb_subscribers:
            try:
                callback(new_state, details)
            except Exception:
                pass

    def subscribe_orb_state(self, callback: Callable[[str, Optional[str]], None]):
        """Subscribe to live orb state transitions."""
        if callback not in self._orb_subscribers:
            self._orb_subscribers.append(callback)

    def unsubscribe_orb_state(self, callback: Callable[[str, Optional[str]], None]):
        if callback in self._orb_subscribers:
            self._orb_subscribers.remove(callback)

    # ------------------------------------------------------------------
    # 2. STT MODEL CACHE
    # ------------------------------------------------------------------

    def get_recognizer(self):
        """Lazy-load and cache the Sherpa-ONNX Whisper recognizer in memory."""
        if self._recognizer is None:
            self.set_orb_state(OrbState.THINKING, "Loading Whisper model...")
            self._recognizer = load_recognizer()
            self.set_orb_state(OrbState.READY)
        return self._recognizer

    def transcribe(self, waveform, sample_rate: int) -> str:
        """Transcribe an audio waveform with low latency using Whisper Tiny."""
        self.set_orb_state(OrbState.THINKING, "Transcribing speech...")
        recognizer = self.get_recognizer()
        text = transcribe_audio(recognizer, waveform, sample_rate)
        return text

    # ------------------------------------------------------------------
    # 3. DYNAMIC UI PANEL BUILDER
    # ------------------------------------------------------------------

    def extract_dynamic_panel(self, intent: str, execution_result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Extract structured telemetry to render rich dynamic UI panels
        (e.g., CPU panel, Memory panel, Disk panel, Process panel).
        """
        if not isinstance(execution_result, dict) or not execution_result.get("success"):
            return None

        results = execution_result.get("results", [])
        if not isinstance(results, list):
            return None

        target_data = None
        for item in results:
            if isinstance(item, dict) and item.get("success") and item.get("intent") == intent:
                target_data = item.get("data")
                break

        if target_data is None and results:
            # Fallback to the first successful result data
            for item in results:
                if isinstance(item, dict) and item.get("success"):
                    target_data = item.get("data")
                    break

        if not target_data:
            return None

        if intent == "storage_overview" and isinstance(target_data, dict):
            if target_data.get("success") is False:
                return {
                    "type": "storage_error",
                    "title": "Folder Request",
                    "status": "Unavailable",
                    "data": {"error": target_data.get("error", "Folder request failed.")},
                }

            folder_panel_types = {
                "folder_browser": ("folder_browser_panel", "Folder Browser"),
                "folder_counts": ("folder_counts_panel", "Folder Counts"),
                "largest_files": ("largest_files_panel", "Largest Files"),
                "largest_folders": ("largest_folders_panel", "Largest Folders"),
                "storage_report": ("storage_report_panel", "Folder Storage Report"),
            }
            folder_panel = folder_panel_types.get(target_data.get("panel_type"))
            if folder_panel:
                return {
                    "type": folder_panel[0],
                    "title": folder_panel[1],
                    "status": (
                        "Partial" if target_data.get("partial") or target_data.get("limit_reached")
                        else "Verified"
                    ),
                    "data": target_data,
                }

        if intent == "file_locator" and isinstance(target_data, dict):
            return {
                "type": "file_locator_panel",
                "title": "File and Folder Results",
                "status": (
                    "Unavailable" if target_data.get("success") is False
                    else "Partial" if target_data.get("partial")
                    else "Verified"
                ),
                "data": target_data,
            }

        if intent == "cpu_monitor":
            usage = target_data.get("overall_usage_percent", 0.0)
            status = "Normal" if usage < 60 else ("Moderate" if usage < 85 else "High")
            return {
                "type": "cpu_panel",
                "title": "CPU Performance Overview",
                "status": status,
                "data": {
                    "overall_usage_percent": usage,
                    "physical_cores": target_data.get("physical_cores", 0),
                    "logical_cores": target_data.get("logical_cores", 0),
                    "per_core_usage_percent": target_data.get("per_core_usage_percent", []),
                    "current_frequency_mhz": target_data.get("current_frequency_mhz"),
                    "min_frequency_mhz": target_data.get("min_frequency_mhz"),
                    "max_frequency_mhz": target_data.get("max_frequency_mhz"),
                    "recommendation": (
                        "CPU is running smoothly."
                        if usage < 60
                        else "Consider closing resource-heavy background tasks."
                    )
                }
            }

        elif intent == "memory_monitor":
            phys = target_data.get("physical_memory", {})
            usage = phys.get("usage_percent", 0.0)
            status = "Normal" if usage < 70 else ("Moderate" if usage < 85 else "High")
            return {
                "type": "memory_panel",
                "title": "Memory / RAM Overview",
                "status": status,
                "data": {
                    "usage_percent": usage,
                    "total_gb": phys.get("total_gb", 0),
                    "used_gb": phys.get("used_gb", 0),
                    "available_gb": phys.get("available_gb", 0),
                    "pressure": target_data.get("memory_pressure", {}).get("status", "normal")
                }
            }

        elif intent == "disk_monitor":
            return {
                "type": "disk_panel",
                "title": "Storage & Drive Overview",
                "status": "Healthy",
                "data": {
                    "drives": target_data if isinstance(target_data, list) else [target_data]
                }
            }

        elif intent == "storage_overview":
            return {
                "type": "storage_overview_panel",
                "title": "Storage Overview",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "storage_applications":
            return {
                "type": "applications_panel",
                "title": "Installed Applications",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "storage_games":
            return {
                "type": "applications_panel",
                "title": "Installed Games",
                "status": "Verified",
                "data": {
                    "applications": target_data.get("games", []) if isinstance(target_data, dict) else [],
                    "application_count": target_data.get("game_count", 0) if isinstance(target_data, dict) else 0,
                },
            }

        elif intent == "largest_files":
            return {
                "type": "largest_files_panel",
                "title": "Largest Files",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "largest_folders":
            return {
                "type": "largest_folders_panel",
                "title": "Largest Folders",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "duplicate_files":
            return {
                "type": "duplicates_panel",
                "title": "Duplicate Files",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "storage_recommendations":
            return {
                "type": "recommendations_panel",
                "title": "Storage Recommendations",
                "status": "Verified",
                "data": target_data if isinstance(target_data, dict) else {},
            }

        elif intent == "process_resource_monitor":
            top_cpu = target_data.get("top_cpu_processes", {}).get("top_processes", [])
            top_mem = target_data.get("top_memory_processes", {}).get("top_processes", [])
            return {
                "type": "process_panel",
                "title": "Top Resource Consumers",
                "status": "Active",
                "data": {
                    "top_cpu": top_cpu,
                    "top_memory": top_mem
                }
            }

        elif intent == "system_info":
            return {
                "type": "system_panel",
                "title": "System Information",
                "status": "Verified",
                "data": target_data
            }

        return None

    @staticmethod
    def _current_folder_path() -> Optional[str]:
        execution_result = conversation_context.get_last_execution_result()
        if not isinstance(execution_result, dict):
            return None
        results = execution_result.get("results", [])
        if not isinstance(results, list):
            return None
        for item in results:
            data = item.get("data") if isinstance(item, dict) else None
            if (
                isinstance(data, dict)
                and data.get("panel_type") in {
                    "folder_browser",
                    "folder_counts",
                    "largest_files",
                    "largest_folders",
                    "storage_report",
                }
                and isinstance(data.get("folder_path"), str)
            ):
                return data["folder_path"]
        return None

    @staticmethod
    def _file_locator_data(execution_result: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not isinstance(execution_result, dict):
            return None
        results = execution_result.get("results", [])
        if not isinstance(results, list):
            return None
        for item in results:
            data = item.get("data") if isinstance(item, dict) else None
            if (
                isinstance(item, dict)
                and item.get("intent") == "file_locator"
                and isinstance(data, dict)
            ):
                return data
        return None

    # ------------------------------------------------------------------
    # 4. UNIFIED CONVERSATION & COMMAND PROCESSING
    # ------------------------------------------------------------------

    def process_command(
        self,
        user_input: str,
        speak_aloud: bool = True,
        source: str = "voice"
    ) -> Dict[str, Any]:
        """
        Execute user query through the unified conversation pipeline:
        - Understand input & handle contextual follow-up questions
        - Execute OS command via safety allowlist
        - Maintain conversation context across turns
        - Generate dynamic panel visualization data
        - Speak assistant response via offline Windows SAPI TTS
        """
        start_time = time.perf_counter()

        if not isinstance(user_input, str) or not user_input.strip():
            return {
                "success": False,
                "user_input": "",
                "response": "Please provide a valid question or command.",
                "intent": None,
                "is_followup": False,
                "dynamic_panel": None,
                "audio_spoken": False,
                "elapsed_seconds": 0.0
            }

        user_input = user_input.strip()
        self.set_orb_state(OrbState.THINKING, f"Processing '{user_input}'...")

        # Step 1: Follow-up check
        conversation_result = understand_user_input(user_input)
        is_followup = conversation_result.get("input_type") == "followup"

        response_text = ""
        intent = None
        execution_result = None
        dynamic_panel = None

        if is_followup:
            action = conversation_result.get("action")
            previous_intent = conversation_result.get("previous_intent")
            intent = previous_intent

            previous_context = conversation_context.get_context()
            previous_input = previous_context.get("last_user_input") or ""
            resource_type = determine_resource_type(previous_input)

            if action == "resource_consumers":
                cmd = "Which apps are using the most memory?" if resource_type == "memory" else "What is consuming my CPU?"
                execution_result = execute_command(cmd)
                if execution_result.get("success"):
                    response_text = generate_resource_consumer_response(execution_result)
                    intent = "process_resource_monitor"
                    dynamic_panel = self.extract_dynamic_panel(intent, execution_result)
                    conversation_context.update_context(
                        user_input=user_input,
                        intent=intent,
                        execution_result=execution_result,
                        response=response_text
                    )
                else:
                    response_text = generate_response(execution_result)

            elif action == "explain_process":
                if previous_intent != "process_resource_monitor":
                    response_text = "I could not identify the process you are referring to. First ask which processes are consuming CPU or memory."
                else:
                    cmd = "Which apps are using the most memory?" if resource_type == "memory" else "What is consuming my CPU?"
                    execution_result = execute_command(cmd)
                    if execution_result.get("success"):
                        pid = get_top_process_pid(execution_result, resource_type=resource_type)
                        inspection_result = None
                        if pid is not None:
                            inspection_result = execute_deep_process_inspection(pid=pid, user_input=user_input)
                        response_text = generate_process_explanation_response(
                            execution_result=execution_result,
                            resource_type=resource_type,
                            inspection_result=inspection_result
                        )
                        intent = "process_resource_monitor"
                        dynamic_panel = self.extract_dynamic_panel(intent, execution_result)
                        conversation_context.update_context(
                            user_input=previous_input or user_input,
                            intent=intent,
                            execution_result=execution_result,
                            response=response_text
                        )
                    else:
                        response_text = generate_response(execution_result)

            elif action in ("locator_path", "locator_more_results", "locator_continue"):
                if previous_intent != "file_locator":
                    response_text = "There is no recent file or folder search to follow up on."
                else:
                    execution_result = previous_context.get("last_execution_result")
                    locator_data = self._file_locator_data(execution_result)
                    if locator_data is None:
                        response_text = "The previous file or folder search results are unavailable."
                    elif action == "locator_continue":
                        previous_budget = locator_data.get("time_limit_seconds", 5.0)
                        if (
                            isinstance(previous_budget, bool)
                            or not isinstance(previous_budget, (int, float))
                            or previous_budget < 0.01
                        ):
                            previous_budget = 5.0
                        previous_scan_limit = locator_data.get("scan_limit", 20000)
                        if (
                            isinstance(previous_scan_limit, bool)
                            or not isinstance(previous_scan_limit, int)
                            or previous_scan_limit < 1
                        ):
                            previous_scan_limit = 20000
                        next_budget = min(60.0, max(5.0, float(previous_budget) * 2))
                        next_scan_limit = min(
                            100000,
                            max(20000, previous_scan_limit * 2),
                        )
                        if not locator_data.get("partial"):
                            dynamic_panel = self.extract_dynamic_panel("file_locator", execution_result)
                            response_text = "The previous file search is already complete."
                        elif (
                            next_budget <= previous_budget
                            and next_scan_limit <= previous_scan_limit
                        ):
                            dynamic_panel = self.extract_dynamic_panel("file_locator", execution_result)
                            response_text = (
                                "The search is still incomplete and has reached the maximum "
                                "time and entry budgets. Refine the name or location."
                            )
                        elif not previous_input:
                            response_text = "The previous search command is unavailable, so it cannot be continued."
                        else:
                            execution_result = execute_command(
                                previous_input,
                                locator_max_seconds=next_budget,
                                locator_max_scan_entries=next_scan_limit,
                            )
                            continued_data = self._file_locator_data(execution_result)
                            if continued_data is None:
                                response_text = generate_response(execution_result)
                            else:
                                dynamic_panel = self.extract_dynamic_panel(
                                    "file_locator",
                                    execution_result,
                                )
                                if continued_data.get("partial"):
                                    response_text = (
                                        f"I continued the filename-only search with a "
                                        f"{next_budget:g}-second budget. It is still incomplete; "
                                        f"{continued_data.get('result_count', 0)} matching result(s) "
                                        "are available so far."
                                    )
                                else:
                                    response_text = (
                                        f"I continued the filename-only search with a "
                                        f"{next_budget:g}-second budget. The search is complete "
                                        f"with {continued_data.get('result_count', 0)} result(s)."
                                    )
                                conversation_context.update_context(
                                    user_input=previous_input,
                                    intent="file_locator",
                                    execution_result=execution_result,
                                    response=response_text,
                                )
                    else:
                        dynamic_panel = self.extract_dynamic_panel("file_locator", execution_result)
                        if action == "locator_path":
                            matches = locator_data.get("results", [])
                            if matches:
                                response_text = f"The first result is located at {matches[0].get('path', 'an unavailable path')}."
                            else:
                                response_text = "The previous search did not return a matching path."
                        elif locator_data.get("truncated"):
                            response_text = (
                                "The search reached a configured result or scan limit. "
                                "Refine the name, type, or location to narrow the results."
                            )
                        elif locator_data.get("result_count", 0) > 10:
                            response_text = (
                                "More results are available in the results panel. "
                                "Use its Show 10 more button to reveal them."
                            )
                        else:
                            response_text = "There are no additional results beyond those shown in the panel."
                        conversation_context.update_context(
                            user_input=previous_input or user_input,
                            intent="file_locator",
                            execution_result=execution_result,
                            response=response_text
                        )

            else:
                # Metric evaluation follow-ups ("Is that high?", "Why is that?", etc.)
                if previous_intent in FRESH_COMMANDS:
                    fresh_cmd = FRESH_COMMANDS[previous_intent]
                    execution_result = execute_command(fresh_cmd)
                    if execution_result.get("success"):
                        response_text = generate_followup_response(
                            action=action,
                            intent=previous_intent,
                            execution_result=execution_result
                        )
                        dynamic_panel = self.extract_dynamic_panel(previous_intent, execution_result)
                        conversation_context.update_context(
                            user_input=user_input,
                            intent=previous_intent,
                            execution_result=execution_result,
                            response=response_text
                        )
                    else:
                        response_text = generate_response(execution_result)
                else:
                    response_text = "I could not identify which system metric you are referring to. Please specify CPU, memory, disk, or network."

        else:
            # Check for ambiguous follow-up without prior context
            if not conversation_context.has_context() and is_ambiguous_followup(user_input):
                response_text = "Which metric are you referring to: CPU, memory, or disk? Please specify so I can check it."
            else:
                routing = route_command(user_input)
                intent = routing.get("intent")

                if intent == "greeting":
                    response_text = "Hello! I am IntelliOS. How can I help you today?"
                elif intent == "help":
                    response_text = (
                        "I can monitor your system resources, including CPU usage, "
                        "memory, disk space, network activity, and running processes. "
                        "Try asking 'What is my CPU usage?'"
                    )
                elif not routing.get("success"):
                    response_text = (
                        "Sorry, I could not understand that command. "
                        "Try asking 'What is my CPU usage?' or 'Show my memory usage'."
                    )
                else:
                    execution_result = execute_command(
                        user_input,
                        folder_context_path=self._current_folder_path(),
                    )
                    if intent == "process_resource_monitor":
                        response_text = generate_resource_consumer_response(execution_result)
                    else:
                        response_text = generate_response(execution_result)

                    dynamic_panel = self.extract_dynamic_panel(intent, execution_result)

                    if execution_result.get("success"):
                        conversation_context.update_context(
                            user_input=user_input,
                            intent=intent,
                            execution_result=execution_result,
                            response=response_text
                        )

        # Step 2: Speak aloud via offline Windows SAPI TTS
        audio_spoken = False
        if speak_aloud and response_text:
            # Optimize spoken voice latency for lengthy process listings
            spoken_text = response_text
            if "Top CPU-consuming processes:" in response_text:
                top_proc_names = []
                for line in response_text.splitlines():
                    if ". " in line and "% CPU" in line:
                        proc_name = line.split(". ")[1].split(" (")[0]
                        top_proc_names.append(proc_name)
                if top_proc_names:
                    spoken_text = (
                        f"The top processes using your CPU are {', '.join(top_proc_names[:2])}. "
                        "The full process panel is displayed on your screen."
                    )

            self.set_orb_state(OrbState.SPEAKING, spoken_text)
            try:
                speak_text(spoken_text)
                audio_spoken = True
            except Exception as tts_err:
                print(f"[UnifiedPipeline] SAPI TTS note: {tts_err}")
            finally:
                self.set_orb_state(OrbState.READY)
        else:
            self.set_orb_state(OrbState.READY)

        elapsed = round(time.perf_counter() - start_time, 3)

        return {
            "success": True,
            "user_input": user_input,
            "intent": intent,
            "is_followup": is_followup,
            "response": response_text,
            "dynamic_panel": dynamic_panel,
            "execution_result": execution_result,
            "audio_spoken": audio_spoken,
            "source": source,
            "elapsed_seconds": elapsed
        }


# Global pipeline instance
pipeline = UnifiedVoicePipeline()
