# IntelliOS – Intelligent Windows Desktop Assistant

### A Voice-First Intelligent Desktop Assistant for Windows

IntelliOS is an intelligent desktop assistant designed to make Windows system interaction easier, smarter, and more convenient. It allows users to interact with their laptop using natural-language text and voice commands to retrieve system information, monitor resources, analyze storage, and locate files and folders.

Instead of switching between multiple Windows utilities, IntelliOS provides a centralized assistant interface that gathers relevant information on demand and displays it through dynamic result panels.

---

## 1. Project Overview

Managing a computer often requires navigating through multiple system settings, folders, and monitoring utilities. Finding specific files, checking memory usage, identifying storage issues, and inspecting running processes can become time-consuming.

IntelliOS aims to simplify these tasks through a unified, intelligent desktop assistant.

Users can simply enter commands such as:

- "Show my CPU usage."
- "Show my memory usage."
- "Which drive has the most free space?"
- "Find all PDFs in my Downloads folder."
- "Show my largest files."
- "Find duplicate files."
- "Show my installed applications."

IntelliOS processes these requests and returns relevant information through an interactive interface.

## 2. Key Features

### 2.1 System Monitoring
- Real-time CPU usage information.
- RAM and memory usage monitoring.
- Disk and drive information.
- Network interface information.
- System information overview.
- Process inspection to identify resource-consuming applications.

### 2.2 Storage Management and Analysis
- Overview of disk storage and available space.
- Identification of drives with the most free space.
- Detection and listing of large files and folders.
- Installed application inventory.
- Installed game inventory.
- Duplicate-file detection.
- Storage recommendations based on available drive information.

### 2.3 Intelligent File and Folder Locator
- Search files using exact or partial filenames.
- Search files by extensions such as PDF, DOCX, XLSX, JPG, MP4, and Python files.
- Locate folders using their names.
- Search within recognized locations such as Downloads, Documents, and Desktop.
- Display exact file paths and file metadata.
- Show file type, size, modified date, and parent location.
- Support multiple search results with relevance ordering and pagination.

### 2.4 Voice and Text Interaction
- Interact with IntelliOS using text commands.
- Offline speech recognition using Sherpa-ONNX.
- Whisper Tiny multilingual INT8 model for speech recognition.
- Windows SAPI for speech output.
- Shared command-processing pipeline for voice and text requests.

### 2.5 Intelligent Assistant Interface
- Centralized assistant-based interface.
- Dynamic result panels that appear when required.
- Suggested commands for easier interaction.
- Dark futuristic UI with blue, cyan, and violet accents.
- Context-aware follow-up questions for supported commands.

### 2.6 Safety and Privacy
- Read-only system inspection by default.
- No automatic file deletion, movement, or modification.
- No application uninstallation or registry modification.
- No shutdown or restart execution.
- Validated filesystem search locations.
- Bounded scans using execution-time and file-count limits.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Operating System | Windows 11 |
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Backend | Python |
| Speech Recognition | Sherpa-ONNX |
| Speech Recognition Model | Whisper Tiny Multilingual INT8 |
| Speech Output | Windows SAPI / System.Speech |
| System Integration | Python OS and filesystem modules |

## 4. System Architecture

IntelliOS follows a frontend-backend architecture.

### Workflow

1. User enters a text command or provides a voice request.
2. The frontend sends the request to the Python backend.
3. The command router identifies the user's intent.
4. The safety manager checks whether the requested operation is permitted.
5. The executor calls the appropriate operating-system module.
6. The backend processes the information and generates a response.
7. The frontend displays the result through a contextual dynamic panel.

## 5. Example Commands

| Category | Example Command |
|---|---|
| CPU | Show my CPU usage |
| Memory | Show my memory usage |
| Processes | What is consuming my CPU? |
| Disk | Show my disk usage |
| Network | Show my network information |
| System | Show my system information |
| Storage | Give me a storage report |
| Large Files | Show my largest files |
| Applications | Show my installed applications |
| Duplicate Files | Find duplicate files |
| File Search | Find my resume PDF |
| Folder Search | Find folders named IntelliOS |

## 6. Testing and Validation

The project underwent multiple backend and frontend validation rounds.

Reported testing results include:

- File Locator and Safety: 54 PASS, 0 FAIL, 2 SKIPPED.
- Storage and Conversation Regression: 20/20 PASS.
- Folder Command Regression: 14 PASS, 0 FAIL.
- File Ranking: 10/10 PASS.
- Storage Inventory: 6/6 PASS.
- Storage Recommendations: 8/8 PASS.
- Memory Validation: 7/7 PASS.
- Process Validation: 9/9 PASS.
- Frontend Production Build: PASS.
- Python Compilation and Import Checks: PASS.

Note: These are reported development test results. Some environment-specific and live voice tests remain to be completed.

## 7. Current Limitations

- Large folder searches may return partial results when configured scan limits are reached.
- File searching is based on filenames, extensions, and metadata; document contents are not searched.
- Full live microphone-to-speech end-to-end validation requires additional testing.
- Duplicate-file scans may stop when configured file-count limits are reached.
- Some filesystem permission and symbolic-link scenarios require further validation.

## 8. Future Enhancements

- Improve resumable file and folder scanning.
- Introduce configurable scan durations.
- Improve live voice interaction and end-to-end testing.
- Enhance progress reporting during large filesystem scans.
- Expand folder navigation and result presentation.
- Strengthen API origin protection and filesystem security checks.
- Improve the overall assistant experience and responsiveness.

## 9. Conclusion

IntelliOS brings together operating-system monitoring, storage management, intelligent file searching, and voice-based interaction into one unified desktop assistant.

The project focuses on making system information more accessible through natural-language commands while maintaining a read-only and safety-focused approach.

It demonstrates the practical application of Operating System concepts, Python programming, frontend development, system integration, and human-computer interaction.

---

**Developed by Team - Golden Bugs**
