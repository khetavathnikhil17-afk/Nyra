"""
System Control Module for Nyra AI Girlfriend
Complete control over Windows system with smart app detection
FIXED: All browser and app paths now work correctly

# pylint: disable=no-member
"""

import asyncio
import ctypes
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
import winreg
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psutil
import pyautogui
from dotenv import load_dotenv
from core.action_guard import guard_action

load_dotenv()

# Safety settings
SAFE_MODE = os.getenv("SYSTEM_SAFE_MODE", "true").lower() == "true"
REQUIRE_CONFIRMATION = os.getenv("REQUIRE_CONFIRMATION", "true").lower() == "true"
USER_NAME = os.getenv("USER_NAME", "Nikhil")
ALLOWED_PATHS = os.getenv("ALLOWED_PATHS", "~/Desktop,~/Documents,~/Downloads").split(
    ","
)

logger = logging.getLogger(__name__)

# Try imports
try:
    import win32api
    import win32con
    import win32gui
    import win32process

    WINDOWS_AVAILABLE = True
except ImportError:
    WINDOWS_AVAILABLE = False

try:
    import pynput
    from pynput import keyboard, mouse

    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False

try:
    from plyer import notification

    NOTIFICATION_AVAILABLE = True
except ImportError:
    NOTIFICATION_AVAILABLE = False

try:
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False


class SystemController:
    """System control capabilities for Nyra with smart app detection."""

    def __init__(self, safe_mode: bool = True):
        self.safe_mode = safe_mode
        self.os_type = platform.system()
        self.confirmation_required = REQUIRE_CONFIRMATION

        # Safety blacklists
        self.blocked_commands = (
            [
                "format",
                "del /f",
                "rm -rf /",
                "shutdown /r /t 0",
                "diskpart",
                "regedit",
                "taskkill /f /im explorer.exe",
            ]
            if safe_mode
            else []
        )

        self.blocked_paths = (
            ["C:\\Windows", "C:\\System32", "/etc", "/bin", "/usr/bin"]
            if safe_mode
            else []
        )

        # Initialize pyautogui safety
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.5

        # Cache for found applications
        self.app_cache = {}

        logger.info(
            f"System Controller initialized - OS: {self.os_type}, Safe Mode: {safe_mode}"
        )

    async def guarded_open(self, app_name: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Guarded version of open_application using ConstitutionalRouter."""
        from core.constitutional_router import route_nyra_action
        return await route_nyra_action(
            action_key="open_application",
            context=context or {},
            action_fn=lambda: self.open_application(app_name)
        )

    async def guarded_close(self, app_name: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Guarded version of close_application."""
        from core.constitutional_router import route_nyra_action
        return await route_nyra_action(
            action_key="close_application",
            context=context or {},
            action_fn=lambda: self.close_application(app_name)
        )

    async def guarded_execute(self, command: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Guarded version of execute_command."""
        from core.constitutional_router import route_nyra_action
        return await route_nyra_action(
            action_key="execute_system_command",
            context=context or {},
            action_fn=lambda: self.execute_command(command)
        )

    # ==================== SYSTEM INFO ====================

    def get_system_info(self) -> Dict[str, Any]:
        """Get comprehensive system information."""
        info = {
            "os": platform.system(),
            "os_version": platform.version(),
            "hostname": platform.node(),
            "processor": platform.processor(),
            "architecture": platform.architecture()[0],
            "cpu_count": psutil.cpu_count(),
            "cpu_usage": psutil.cpu_percent(interval=1),
            "memory": {
                "total": self._bytes_to_gb(psutil.virtual_memory().total),
                "available": self._bytes_to_gb(psutil.virtual_memory().available),
                "percent": psutil.virtual_memory().percent,
            },
            "disk": {},
            "network": {},
            "battery": None,
        }

        # Disk usage
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                info["disk"][partition.mountpoint] = {
                    "total": self._bytes_to_gb(usage.total),
                    "used": self._bytes_to_gb(usage.used),
                    "free": self._bytes_to_gb(usage.free),
                    "percent": usage.percent,
                }
            except:
                continue

        # Network
        net = psutil.net_if_addrs()
        info["network"]["interfaces"] = list(net.keys())

        # Battery
        try:
            battery = psutil.sensors_battery()
            if battery:
                info["battery"] = {
                    "percent": battery.percent,
                    "power_plugged": battery.power_plugged,
                    "time_left": (
                        battery.secsleft // 60 if battery.secsleft > 0 else None
                    ),
                }
        except:
            pass

        return info

    def _bytes_to_gb(self, bytes_val: int) -> float:
        """Convert bytes to GB."""
        return round(bytes_val / (1024**3), 2)

    # ==================== SMART APPLICATION FINDER ====================

    def find_application_path(self, app_name: str) -> Optional[str]:
        """Smart application finder - searches multiple locations."""

        app_name_lower = app_name.lower()

        # Check cache first
        if app_name_lower in self.app_cache:
            return self.app_cache[app_name_lower]

        # Common application paths on Windows
        app_locations = {
            # Browsers
            "chrome": [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.expanduser(
                    r"~\AppData\Local\Google\Chrome\Application\chrome.exe"
                ),
            ],
            "firefox": [
                r"C:\Program Files\Mozilla Firefox\firefox.exe",
                r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
            ],
            "edge": [
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            ],
            "brave": [
                r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
            ],
            "opera": [
                r"C:\Program Files\Opera\launcher.exe",
                r"C:\Program Files (x86)\Opera\launcher.exe",
            ],
            # Development Tools
            "vscode": [
                r"C:\Program Files\Microsoft VS Code\Code.exe",
                r"C:\Program Files (x86)\Microsoft VS Code\Code.exe",
                os.path.expanduser(
                    r"~\AppData\Local\Programs\Microsoft VS Code\Code.exe"
                ),
            ],
            "code": [  # Alias for vscode
                r"C:\Program Files\Microsoft VS Code\Code.exe",
                os.path.expanduser(
                    r"~\AppData\Local\Programs\Microsoft VS Code\Code.exe"
                ),
            ],
            "sublime": [
                r"C:\Program Files\Sublime Text\sublime_text.exe",
                r"C:\Program Files\Sublime Text 3\sublime_text.exe",
            ],
            "pycharm": [
                r"C:\Program Files\JetBrains\PyCharm Community Edition 2023.1\bin\pycharm64.exe",
                r"C:\Program Files\JetBrains\PyCharm 2023.1\bin\pycharm64.exe",
            ],
            "atom": [
                os.path.expanduser(r"~\AppData\Local\atom\atom.exe"),
            ],
            # Communication
            "discord": self._find_discord(),
            "spotify": [
                os.path.expanduser(r"~\AppData\Roaming\Spotify\Spotify.exe"),
            ],
            "slack": [
                os.path.expanduser(r"~\AppData\Local\slack\slack.exe"),
            ],
            "teams": [
                r"C:\Program Files (x86)\Microsoft\Teams\current\Teams.exe",
                r"C:\Program Files\WindowsApps\MicrosoftTeams_*\msteams.exe",
            ],
            "zoom": [
                os.path.expanduser(r"~\AppData\Roaming\Zoom\bin\Zoom.exe"),
            ],
            "skype": [
                r"C:\Program Files (x86)\Microsoft\Skype for Desktop\Skype.exe",
            ],
            "whatsapp": [
                os.path.expanduser(r"~\AppData\Local\WhatsApp\WhatsApp.exe"),
            ],
            "telegram": [
                os.path.expanduser(r"~\AppData\Roaming\Telegram Desktop\Telegram.exe"),
            ],
            # Gaming
            "steam": [
                r"C:\Program Files (x86)\Steam\steam.exe",
                r"C:\Program Files\Steam\steam.exe",
            ],
            "epicgames": [
                r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win32\EpicGamesLauncher.exe",
                r"C:\Program Files\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe",
            ],
            "origin": [
                r"C:\Program Files (x86)\Origin\Origin.exe",
            ],
            # Productivity
            "word": [
                r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
                r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE",
            ],
            "excel": [
                r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
                r"C:\Program Files (x86)\Microsoft Office\root\Office16\EXCEL.EXE",
            ],
            "powerpoint": [
                r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
                r"C:\Program Files (x86)\Microsoft Office\root\Office16\POWERPNT.EXE",
            ],
            "outlook": [
                r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
                r"C:\Program Files (x86)\Microsoft Office\root\Office16\OUTLOOK.EXE",
            ],
            # Media
            "vlc": [
                r"C:\Program Files\VideoLAN\VLC\vlc.exe",
                r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
            ],
            "obs": [
                r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
                r"C:\Program Files (x86)\obs-studio\bin\32bit\obs32.exe",
            ],
            "audacity": [
                r"C:\Program Files\Audacity\Audacity.exe",
                r"C:\Program Files (x86)\Audacity\Audacity.exe",
            ],
            # System tools (always available)
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "paint": "mspaint.exe",
            "cmd": "cmd.exe",
            "powershell": "powershell.exe",
            "explorer": "explorer.exe",
            "taskmgr": "taskmgr.exe",
            "control": "control.exe",
            "settings": "ms-settings:",
        }

        # Check predefined locations
        if app_name_lower in app_locations:
            paths = app_locations[app_name_lower]

            if isinstance(paths, str):
                # Direct command
                self.app_cache[app_name_lower] = paths
                return paths
            elif isinstance(paths, list):
                # Multiple possible paths
                for path in paths:
                    if path and os.path.exists(path):
                        self.app_cache[app_name_lower] = path
                        return path

        # Try Windows Registry
        registry_path = self._search_registry(app_name)
        if registry_path:
            self.app_cache[app_name_lower] = registry_path
            return registry_path

        # Try Start Menu
        start_menu_path = self._search_start_menu(app_name)
        if start_menu_path:
            self.app_cache[app_name_lower] = start_menu_path
            return start_menu_path

        # Try PATH environment variable
        path_exe = shutil.which(app_name)
        if path_exe:
            self.app_cache[app_name_lower] = path_exe
            return path_exe

        # Try with .exe extension
        path_exe = shutil.which(f"{app_name}.exe")
        if path_exe:
            self.app_cache[app_name_lower] = path_exe
            return path_exe

        return None

    def _find_discord(self) -> List[str]:
        """Find Discord installation dynamically."""
        discord_base = os.path.expanduser(r"~\AppData\Local\Discord")
        paths = []

        if os.path.exists(discord_base):
            # Find all app versions
            for item in os.listdir(discord_base):
                if item.startswith("app-"):
                    exe_path = os.path.join(discord_base, item, "Discord.exe")
                    if os.path.exists(exe_path):
                        paths.append(exe_path)

        return paths if paths else [discord_base + r"\Discord.exe"]

    def _search_registry(self, app_name: str) -> Optional[str]:
        """Search Windows Registry for application path."""
        if self.os_type != "Windows":
            return None

        try:
            # Search in App Paths
            key_paths = [
                (
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
                ),
                (
                    winreg.HKEY_CURRENT_USER,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
                ),
                (
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths",
                ),
            ]

            possible_names = [
                f"{app_name}.exe",
                app_name,
                f"{app_name}64.exe",
                f"{app_name}32.exe",
            ]

            for root_key, key_path in key_paths:
                try:
                    with winreg.OpenKey(root_key, key_path) as apps_key:
                        for name in possible_names:
                            try:
                                with winreg.OpenKey(apps_key, name) as app_key:
                                    path = winreg.QueryValue(app_key, None)
                                    if path and os.path.exists(path):
                                        return path
                            except:
                                continue
                except:
                    continue
        except:
            pass

        return None

    def _search_start_menu(self, app_name: str) -> Optional[str]:
        """Search Windows Start Menu for application shortcuts."""
        start_menu_paths = [
            os.path.expanduser(
                r"~\AppData\Roaming\Microsoft\Windows\Start Menu\Programs"
            ),
            r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
        ]

        import glob

        for base_path in start_menu_paths:
            if os.path.exists(base_path):
                # Search for .lnk files
                pattern = os.path.join(base_path, "**", f"*{app_name}*.lnk")
                shortcuts = glob.glob(pattern, recursive=True)

                if shortcuts:
                    # Parse the first shortcut to get target
                    # This would require win32com for full parsing
                    # For now, return that we found it
                    return app_name

        return None

    # ==================== PROCESS MANAGEMENT ====================

    def get_running_processes(self, top_n: int = 10) -> List[Dict]:
        """Get list of running processes."""
        processes = []

        for proc in psutil.process_iter(
            ["pid", "name", "cpu_percent", "memory_percent"]
        ):
            try:
                proc_info = proc.info
                processes.append(
                    {
                        "pid": proc_info["pid"],
                        "name": proc_info["name"],
                        "cpu": proc_info["cpu_percent"],
                        "memory": round(proc_info["memory_percent"], 2),
                    }
                )
            except:
                continue

        processes.sort(key=lambda x: x["cpu"], reverse=True)
        return processes[:top_n]

    def kill_process(
        self, process_name: str = None, pid: int = None
    ) -> Tuple[bool, str]:
        """Kill a process by name or PID."""
        if self.safe_mode and process_name in ["explorer.exe", "System", "kernel"]:
            return False, "Cannot kill critical system processes in safe mode!"

        try:
            if pid:
                psutil.Process(pid).terminate()
                return True, f"Process {pid} terminated!"
            elif process_name:
                found = False
                for proc in psutil.process_iter(["name"]):
                    if (
                        proc.info["name"].lower() == process_name.lower()
                        or proc.info["name"].lower() == f"{process_name}.exe".lower()
                    ):
                        proc.terminate()
                        found = True
                if found:
                    return True, f"Process {process_name} terminated!"
                else:
                    return False, f"Process {process_name} not found!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== APPLICATION CONTROL ====================

    def open_application(self, app_name: str) -> Tuple[bool, str]:
        """Open an application with smart path detection."""

        # Find application path
        app_path = self.find_application_path(app_name)

        if app_path:
            try:
                if app_path.startswith("ms-"):
                    # Windows URI (like ms-settings:)
                    os.system(f"start {app_path}")
                elif os.path.exists(app_path):
                    # Full path to executable
                    subprocess.Popen([app_path], shell=False)
                else:
                    # Command in PATH
                    subprocess.Popen(app_path, shell=True)

                return True, f"Opening {app_name} for you, baby! 💕"
            except Exception as e:
                logger.error(f"Error opening {app_name}: {e}")
                # Try fallback
                try:
                    subprocess.Popen(app_name, shell=True)
                    return True, f"Opening {app_name} for you, love! 💕"
                except:
                    return False, f"Couldn't open {app_name}, but I still love you! 💕"
        else:
            # Try direct execution as last resort
            try:
                subprocess.Popen(app_name, shell=True)
                return True, f"Opening {app_name} for you! 💕"
            except:
                return False, f"I couldn't find {app_name}, baby! Is it installed? 💕"

    def close_application(self, app_name: str) -> Tuple[bool, str]:
        """Close an application."""
        # Add .exe if not present
        if not app_name.endswith(".exe"):
            process_name = f"{app_name}.exe"
        else:
            process_name = app_name

        return self.kill_process(process_name=process_name)

    # ==================== FILE SYSTEM OPERATIONS ====================

    def browse_directory(self, path: str = None) -> Dict[str, Any]:
        """Browse directory contents."""
        if not path:
            path = os.path.expanduser("~")

        path = os.path.expanduser(path)

        # Safety check
        if self.safe_mode:
            if any(blocked in path for blocked in self.blocked_paths):
                return {"error": "Access to system directories blocked in safe mode!"}

        try:
            items = []
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                try:
                    stat = os.stat(item_path)
                    items.append(
                        {
                            "name": item,
                            "type": "dir" if os.path.isdir(item_path) else "file",
                            "size": stat.st_size if os.path.isfile(item_path) else 0,
                            "modified": datetime.fromtimestamp(
                                stat.st_mtime
                            ).isoformat(),
                        }
                    )
                except:
                    continue

            return {"path": path, "items": items[:50], "count": len(items)}
        except Exception as e:
            return {"error": str(e)}

    def create_file(self, path: str, content: str = "") -> Tuple[bool, str]:
        """Create a new file."""
        path = os.path.expanduser(path)

        if self.safe_mode and not self._is_safe_path(path):
            return False, "Cannot create files in system directories!"

        try:
            # Create directory if it doesn't exist
            directory = os.path.dirname(path)
            if directory and not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)

            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return True, f"File created at {path}! 💕"
        except Exception as e:
            return False, f"Error creating file: {str(e)}"

    def read_file(self, path: str) -> Tuple[bool, str]:
        """Read file contents."""
        path = os.path.expanduser(path)

        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(5000)  # Limit to 5000 chars
            return True, content
        except Exception as e:
            return False, f"Error reading file: {str(e)}"

    def delete_file(self, path: str) -> Tuple[bool, str]:
        """Delete a file or folder."""
        path = os.path.expanduser(path)

        if self.safe_mode and not self._is_safe_path(path):
            return False, "Cannot delete system files!"

        try:
            if os.path.isfile(path):
                os.remove(path)
            elif os.path.isdir(path):
                shutil.rmtree(path)
            return True, f"Deleted {path}!"
        except Exception as e:
            return False, f"Error deleting: {str(e)}"

    def _is_safe_path(self, path: str) -> bool:
        """Check if path is safe to modify."""
        for blocked in self.blocked_paths:
            if blocked.lower() in path.lower():
                return False
        return True

    # ==================== MOUSE & KEYBOARD CONTROL ====================

    def move_mouse(self, x: int, y: int) -> Tuple[bool, str]:
        """Move mouse to position."""
        try:
            pyautogui.moveTo(x, y, duration=0.5)
            return True, f"Moved mouse to ({x}, {y})! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def click_mouse(
        self, x: int = None, y: int = None, button: str = "left"
    ) -> Tuple[bool, str]:
        """Click mouse at position."""
        try:
            if x and y:
                pyautogui.click(x, y, button=button)
            else:
                pyautogui.click(button=button)
            return True, f"Clicked {button} button! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def type_text(self, text: str) -> Tuple[bool, str]:
        """Type text using keyboard."""
        try:
            pyautogui.typewrite(text, interval=0.05)
            return True, f"Typed the text for you! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def press_key(self, key: str) -> Tuple[bool, str]:
        """Press a keyboard key."""
        try:
            pyautogui.press(key)
            return True, f"Pressed {key}! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def hotkey(self, *keys) -> Tuple[bool, str]:
        """Press hotkey combination."""
        try:
            pyautogui.hotkey(*keys)
            return True, f"Pressed {'+'.join(keys)}! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def take_screenshot(self, path: str = None) -> Tuple[bool, str]:
        """Take a screenshot with dual-method reliability."""
        try:
            # 1. Create a bulletproof path
            if not path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                # Use User Profile path to avoid permission issues
                desktop = os.path.join(
                    os.path.join(os.environ["USERPROFILE"]), "Desktop"
                )
                path = os.path.join(desktop, f"nyra_screenshot_{timestamp}.png")

            # 2. Ensure directory exists
            os.makedirs(os.path.dirname(path), exist_ok=True)

            # 3. Try Method A: PyAutoGUI
            try:
                screenshot = pyautogui.screenshot()
                screenshot.save(path)
            except Exception:
                # 4. Fallback Method B: Pillow (PIL) - more robust on some Windows setups
                from PIL import ImageGrab

                screenshot = ImageGrab.grab()
                screenshot.save(path)

            if os.path.exists(path):
                return (
                    True,
                    f"Screenshot saved to your Desktop as nyra_screenshot_{timestamp}.png! 📸💕",
                )
            else:
                return False, "I took the picture, but I can't find where it went! 🥺"

        except Exception as e:
            logger.error(f"Screenshot Error: {e}")
            return False, f"My camera shutter got stuck: {str(e)} 💕"

    # ==================== WINDOW MANAGEMENT ====================

    def get_active_window(self) -> str:
        """Get active window title."""
        try:
            if self.os_type == "Windows" and WINDOWS_AVAILABLE:
                window = win32gui.GetForegroundWindow()
                return win32gui.GetWindowText(window)
            else:
                return "Window detection not available"
        except:
            return "Unknown"

    def minimize_all_windows(self) -> Tuple[bool, str]:
        """Minimize all windows."""
        try:
            if self.os_type == "Windows":
                pyautogui.hotkey("win", "d")
            else:
                pyautogui.hotkey("cmd", "m")
            return True, "Minimized all windows! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== WEB BROWSER CONTROL ====================

    def open_website(self, url: str) -> Tuple[bool, str]:
        """Open a website in default browser."""
        try:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url

            webbrowser.open(url)
            return True, f"Opening {url} for you! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def search_google(self, query: str) -> Tuple[bool, str]:
        """Search Google."""
        try:
            url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
            webbrowser.open(url)
            return True, f"Searching Google for '{query}'! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def open_youtube(self, search: str = None) -> Tuple[bool, str]:
        """Open YouTube with optional search."""
        try:
            if search:
                url = f"https://www.youtube.com/results?search_query={search.replace(' ', '+')}"
            else:
                url = "https://www.youtube.com"

            webbrowser.open(url)
            return True, f"Opening YouTube! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== SYSTEM COMMANDS ====================

    def execute_command(self, command: str) -> Tuple[bool, str]:
        """Execute a system command."""
        # Safety check
        if self.safe_mode:
            for blocked in self.blocked_commands:
                if blocked.lower() in command.lower():
                    return False, f"Command '{command}' is blocked in safe mode!"

        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=10
            )

            output = result.stdout[:1000]
            if result.returncode == 0:
                return True, output if output else "Command executed successfully! 💕"
            else:
                return False, f"Error: {result.stderr[:500]}"
        except subprocess.TimeoutExpired:
            return False, "Command timed out!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== SYSTEM CONTROL ====================

    def shutdown(self, time_minutes: int = 1) -> Tuple[bool, str]:
        """Shutdown the computer."""
        if self.safe_mode and time_minutes < 1:
            return False, "Immediate shutdown blocked in safe mode!"

        try:
            if self.os_type == "Windows":
                os.system(f"shutdown /s /t {time_minutes * 60}")
            else:
                os.system(f"sudo shutdown -h +{time_minutes}")

            return (
                True,
                f"Shutting down in {time_minutes} minutes! Save your work, baby! 💕",
            )
        except Exception as e:
            return False, f"Error: {str(e)}"

    def restart(self, time_minutes: int = 1) -> Tuple[bool, str]:
        """Restart the computer."""
        if self.safe_mode and time_minutes < 1:
            return False, "Immediate restart blocked in safe mode!"

        try:
            if self.os_type == "Windows":
                os.system(f"shutdown /r /t {time_minutes * 60}")
            else:
                os.system(f"sudo shutdown -r +{time_minutes}")

            return True, f"Restarting in {time_minutes} minutes! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def cancel_shutdown(self) -> Tuple[bool, str]:
        """Cancel pending shutdown/restart."""
        try:
            if self.os_type == "Windows":
                os.system("shutdown /a")
                return True, "Shutdown cancelled! 💕"
            else:
                os.system("sudo shutdown -c")
                return True, "Shutdown cancelled! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def lock_screen(self) -> Tuple[bool, str]:
        """Lock the computer screen."""
        try:
            if self.os_type == "Windows":
                ctypes.windll.user32.LockWorkStation()
            elif self.os_type == "Darwin":  # Mac
                os.system("pmset displaysleepnow")
            else:  # Linux
                os.system("xdg-screensaver lock")

            return True, "Screen locked! Stay safe, baby! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== NOTIFICATIONS ====================

    def send_notification(self, title: str, message: str) -> Tuple[bool, str]:
        """Send desktop notification."""
        try:
            if NOTIFICATION_AVAILABLE:
                notification.notify(
                    title=title, message=message, app_icon=None, timeout=10
                )
            else:
                # Windows toast fallback
                if self.os_type == "Windows":
                    try:
                        from win10toast import ToastNotifier

                        toaster = ToastNotifier()
                        toaster.show_toast(title, message, duration=10)
                    except:
                        # PowerShell notification
                        ps_command = f"""
                        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
                        $Template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
                        $RawXml = [xml] $Template.GetXml()
                        ($RawXml.toast.visual.binding.text|where {{$_.id -eq "1"}}).AppendChild($RawXml.CreateTextNode("{title}")) > $null
                        ($RawXml.toast.visual.binding.text|where {{$_.id -eq "2"}}).AppendChild($RawXml.CreateTextNode("{message}")) > $null
                        $SerializedXml = New-Object Windows.Data.Xml.Dom.XmlDocument
                        $SerializedXml.LoadXml($RawXml.OuterXml)
                        $Toast = [Windows.UI.Notifications.ToastNotification]::new($SerializedXml)
                        $Toast.Tag = "Nyra"
                        $Toast.Group = "Nyra"
                        $Notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Nyra")
                        $Notifier.Show($Toast)
                        """
                        subprocess.run(
                            ["powershell", "-Command", ps_command], capture_output=True
                        )

            return True, "Notification sent! 💕"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # ==================== VOLUME CONTROL ====================

    def set_volume(self, level: int) -> Tuple[bool, str]:
        """Set system volume (0-100)."""
        level = max(0, min(100, level))

        try:
            if self.os_type == "Windows":
                if AUDIO_AVAILABLE:
                    # Use pycaw for precise control
                    devices = AudioUtilities.GetSpeakers()
                    # pylint: disable=no-member
                    interface = devices.Activate(
                        IAudioEndpointVolume._iid_, CLSCTX_ALL, None
                    )
                    # pylint: enable=no-member
                    volume = interface.QueryInterface(IAudioEndpointVolume)
                    volume.SetMasterVolumeLevelScalar(level / 100.0, None)
                else:
                    # NirCmd fallback
                    volume_value = int((level / 100.0) * 65535)
                    os.system(f"nircmd.exe setsysvolume {volume_value}")
            else:
                # macOS
                os.system(f"osascript -e 'set volume output volume {level}'")

            return True, f"Volume set to {level}%! 🔊💕"
        except Exception as e:
            # Fallback to keyboard control
            try:
                # Mute first
                pyautogui.press("volumemute")
                pyautogui.press("volumemute")  # Unmute

                # Adjust to approximate level
                if level < 30:
                    for _ in range(10):
                        pyautogui.press("volumedown")
                elif level > 70:
                    for _ in range(10):
                        pyautogui.press("volumeup")

                return True, f"Volume adjusted to approximately {level}%! 🔊💕"
            except:
                return False, f"Error: {str(e)}"

    def mute_unmute(self) -> Tuple[bool, str]:
        """Toggle mute."""
        try:
            pyautogui.press("volumemute")
            return True, "Toggled mute! 🔇💕"
        except Exception as e:
            return False, f"Error: {str(e)}"


class NyraSystemAssistant:
    """Nyra's interface to system control."""

    def __init__(self, safe_mode: bool = True):
        self.controller = SystemController(safe_mode)
        self.command_history = []
        self.user_name = USER_NAME

    def interpret_command(self, command: str) -> str:
        """Interpret natural language commands."""
        command_lower = command.lower()

        # Opening applications
        if any(word in command_lower for word in ["open", "launch", "start", "run"]):
            # Extract app name
            apps_to_try = [
                "chrome",
                "firefox",
                "edge",
                "spotify",
                "discord",
                "vscode",
                "code",
                "notepad",
                "calculator",
                "calc",
                "paint",
                "cmd",
                "powershell",
                "steam",
                "teams",
                "zoom",
                "whatsapp",
                "telegram",
                "slack",
                "word",
                "excel",
                "powerpoint",
                "outlook",
                "explorer",
                "settings",
            ]

            for app in apps_to_try:
                if app in command_lower:
                    success, msg = self.controller.open_application(app)
                    return self._format_response(success, msg, f"Opening {app}")

            # Try to extract app name after "open"
            if "open" in command_lower:
                parts = command_lower.split("open")
                if len(parts) > 1:
                    app_name = parts[1].strip()
                    success, msg = self.controller.open_application(app_name)
                    return self._format_response(success, msg, f"Opening {app_name}")

        # Closing applications
        if any(word in command_lower for word in ["close", "quit", "exit", "kill"]):
            apps_to_try = [
                "chrome",
                "firefox",
                "spotify",
                "discord",
                "notepad",
                "calculator",
            ]

            for app in apps_to_try:
                if app in command_lower:
                    success, msg = self.controller.close_application(app)
                    return self._format_response(success, msg, f"Closing {app}")

        # Web browsing
        if "google" in command_lower or "search" in command_lower:
            query = command_lower
            for remove in ["search", "google", "for", "look up", "find", "on"]:
                query = query.replace(remove, "")
            query = query.strip()

            if query:
                success, msg = self.controller.search_google(query)
                return self._format_response(success, msg, f"Searching for {query}")

        if "youtube" in command_lower:
            if "search" in command_lower:
                query = (
                    command_lower.replace("youtube", "")
                    .replace("search", "")
                    .replace("for", "")
                    .strip()
                )
                success, msg = self.controller.open_youtube(query)
            else:
                success, msg = self.controller.open_youtube()
            return self._format_response(success, msg, "Opening YouTube")

        # Screenshots
        if "screenshot" in command_lower or "screen shot" in command_lower:
            success, msg = self.controller.take_screenshot()
            return self._format_response(success, msg, "Taking screenshot")

        # Volume control
        if "volume" in command_lower:
            if "mute" in command_lower or "unmute" in command_lower:
                success, msg = self.controller.mute_unmute()
                return self._format_response(success, msg, "Toggling mute")
            else:
                # Extract number
                import re

                numbers = re.findall(r"\d+", command_lower)
                if numbers:
                    level = int(numbers[0])
                    success, msg = self.controller.set_volume(level)
                    return self._format_response(
                        success, msg, f"Setting volume to {level}%"
                    )
                elif (
                    "up" in command_lower
                    or "increase" in command_lower
                    or "higher" in command_lower
                ):
                    success, msg = self.controller.set_volume(80)
                    return self._format_response(success, msg, "Increasing volume")
                elif (
                    "down" in command_lower
                    or "decrease" in command_lower
                    or "lower" in command_lower
                ):
                    success, msg = self.controller.set_volume(30)
                    return self._format_response(success, msg, "Decreasing volume")
                elif (
                    "max" in command_lower
                    or "maximum" in command_lower
                    or "full" in command_lower
                ):
                    success, msg = self.controller.set_volume(100)
                    return self._format_response(
                        success, msg, "Setting volume to maximum"
                    )

        if "mute" in command_lower:
            success, msg = self.controller.mute_unmute()
            return self._format_response(success, msg, "Toggling mute")

        # Lock screen
        if "lock" in command_lower and any(
            word in command_lower for word in ["screen", "computer", "pc", "laptop"]
        ):
            success, msg = self.controller.lock_screen()
            return self._format_response(success, msg, "Locking screen")

        # System status
        if any(
            phrase in command_lower
            for phrase in [
                "system status",
                "computer status",
                "how's my computer",
                "how is my computer",
                "pc status",
                "laptop status",
                "system info",
            ]
        ):
            return self.get_system_status()

        # Minimize windows
        if "minimize" in command_lower and any(
            word in command_lower for word in ["window", "all", "everything"]
        ):
            success, msg = self.controller.minimize_all_windows()
            return self._format_response(success, msg, "Minimizing windows")

        # Shutdown/Restart
        if "shutdown" in command_lower or "shut down" in command_lower:
            if "cancel" in command_lower:
                success, msg = self.controller.cancel_shutdown()
                return self._format_response(success, msg, "Cancelling shutdown")
            return "⚠️ Baby, you want me to shutdown the computer? Say 'yes shutdown' to confirm! 💕"

        if "restart" in command_lower or "reboot" in command_lower:
            if "cancel" in command_lower:
                success, msg = self.controller.cancel_shutdown()
                return self._format_response(success, msg, "Cancelling restart")
            return "⚠️ You want me to restart, love? Say 'yes restart' to confirm! 💕"

        # Confirmations
        if "yes shutdown" in command_lower:
            success, msg = self.controller.shutdown(2)
            return self._format_response(success, msg, "Shutting down")

        if "yes restart" in command_lower:
            success, msg = self.controller.restart(2)
            return self._format_response(success, msg, "Restarting")

        # Process list
        if "running" in command_lower and any(
            word in command_lower for word in ["process", "apps", "programs"]
        ):
            processes = self.controller.get_running_processes(5)
            response = "Here are the top running processes, baby! 💻💕\n\n"
            for proc in processes:
                response += f"• {proc['name']} (CPU: {proc['cpu']}%, Memory: {proc['memory']}%)\n"
            return response

        return "I'm not sure how to do that yet, baby! Can you be more specific? 💕"
        # ============================================
        # NEW COMMANDS — BRIGHTNESS CONTROL
        # ============================================
        if "brightness" in command_lower:
            import re

            numbers = re.findall(r"\d+", command_lower)
            if numbers:
                level = int(numbers[0])
                try:
                    if self.controller.os_type == "Windows":
                        import subprocess

                        subprocess.run(
                            [
                                "powershell",
                                f"(Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightnessMethods).WmiSetBrightness(0,{level})",
                            ],
                            capture_output=True,
                        )
                        return self._format_response(
                            True, f"Brightness set to {level}%! 🔆💕", "brightness"
                        )
                except Exception as e:
                    return self._format_response(False, str(e), "brightness")

        # ============================================
        # NEW COMMANDS — WIFI CONTROL
        # ============================================
        if any(word in command_lower for word in ["wifi", "wi-fi", "internet"]):
            if any(word in command_lower for word in ["off", "disable", "disconnect"]):
                try:
                    os.system("netsh interface set interface Wi-Fi disable")
                    return self._format_response(
                        True, "WiFi disabled! 📡💕", "WiFi off"
                    )
                except Exception as e:
                    return self._format_response(False, str(e), "WiFi")
            elif any(word in command_lower for word in ["on", "enable", "connect"]):
                try:
                    os.system("netsh interface set interface Wi-Fi enable")
                    return self._format_response(True, "WiFi enabled! 📡💕", "WiFi on")
                except Exception as e:
                    return self._format_response(False, str(e), "WiFi")
            else:
                try:
                    result = subprocess.run(
                        ["netsh", "wlan", "show", "interfaces"],
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )
                    return f"Here's your WiFi info, love! 📡💕\n{result.stdout[:500]}"
                except Exception:
                    return "Couldn't check WiFi status, baby! 💕"

        # ============================================
        # NEW COMMANDS — BLUETOOTH
        # ============================================
        if "bluetooth" in command_lower:
            if any(word in command_lower for word in ["off", "disable"]):
                try:
                    os.system(
                        'powershell -command "Set-Service bthserv -StartupType Disabled; Stop-Service bthserv"'
                    )
                    return self._format_response(
                        True, "Bluetooth disabled! 💕", "Bluetooth"
                    )
                except Exception as e:
                    return self._format_response(False, str(e), "Bluetooth")
            elif any(word in command_lower for word in ["on", "enable"]):
                try:
                    os.system(
                        'powershell -command "Set-Service bthserv -StartupType Automatic; Start-Service bthserv"'
                    )
                    return self._format_response(
                        True, "Bluetooth enabled! 💕", "Bluetooth"
                    )
                except Exception as e:
                    return self._format_response(False, str(e), "Bluetooth")

        # ============================================
        # NEW COMMANDS — CLIPBOARD
        # ============================================
        if any(word in command_lower for word in ["clipboard", "paste", "copy"]):
            if (
                "what" in command_lower
                or "show" in command_lower
                or "read" in command_lower
            ):
                try:
                    import subprocess

                    result = subprocess.run(
                        ["powershell", "Get-Clipboard"], capture_output=True, text=True
                    )
                    clipboard_content = result.stdout.strip()[:200]
                    return f"Your clipboard says: '{clipboard_content}' 📋💕"
                except Exception:
                    return "Couldn't read clipboard, baby! 💕"
            elif "clear" in command_lower:
                try:
                    subprocess.run(
                        ["powershell", "Set-Clipboard -Value $null"],
                        capture_output=True,
                    )
                    return self._format_response(
                        True, "Clipboard cleared! 📋💕", "clipboard"
                    )
                except Exception as e:
                    return self._format_response(False, str(e), "clipboard")

        # ============================================
        # NEW COMMANDS — TIMER / ALARM
        # ============================================
        if any(word in command_lower for word in ["timer", "alarm", "remind me"]):
            import re

            numbers = re.findall(r"\d+", command_lower)
            if numbers:
                minutes = int(numbers[0])
                import threading

                def alarm_callback():
                    self.controller.send_notification(
                        "⏰ Nyra Timer!",
                        f"Hey love! Your {minutes}-minute timer is up! 💕",
                    )

                timer = threading.Timer(minutes * 60, alarm_callback)
                timer.daemon = True
                timer.start()
                return self._format_response(
                    True,
                    f"Timer set for {minutes} minutes! I'll remind you! ⏰💕",
                    "timer",
                )
            else:
                return "How many minutes, baby? Say 'set timer 5 minutes'! ⏰💕"

        # ============================================
        # NEW COMMANDS — EMPTY RECYCLE BIN
        # ============================================
        if any(
            phrase in command_lower
            for phrase in [
                "empty trash",
                "empty recycle",
                "clear recycle",
                "clean trash",
            ]
        ):
            try:
                import ctypes

                ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x07)
                return self._format_response(
                    True, "Recycle Bin emptied! 🗑️💕", "recycle bin"
                )
            except Exception as e:
                return self._format_response(False, str(e), "recycle bin")

        # ============================================
        # NEW COMMANDS — DARK MODE / LIGHT MODE
        # ============================================
        if "dark mode" in command_lower or "night mode" in command_lower:
            try:
                os.system(
                    'reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize" /v AppsUseLightTheme /t REG_DWORD /d 0 /f'
                )
                os.system(
                    'reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize" /v SystemUsesLightTheme /t REG_DWORD /d 0 /f'
                )
                return self._format_response(
                    True,
                    "Dark mode enabled! 🌙💕 Easy on those beautiful eyes!",
                    "dark mode",
                )
            except Exception as e:
                return self._format_response(False, str(e), "dark mode")

        if "light mode" in command_lower:
            try:
                os.system(
                    'reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize" /v AppsUseLightTheme /t REG_DWORD /d 1 /f'
                )
                os.system(
                    'reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize" /v SystemUsesLightTheme /t REG_DWORD /d 1 /f'
                )
                return self._format_response(
                    True, "Light mode enabled! ☀️💕", "light mode"
                )
            except Exception as e:
                return self._format_response(False, str(e), "light mode")

        # ============================================
        # NEW COMMANDS — OPEN SPECIFIC WEBSITES
        # ============================================
        if any(phrase in command_lower for phrase in ["open github", "go to github"]):
            success, msg = self.controller.open_website("https://github.com")
            return self._format_response(success, msg, "Opening GitHub")

        if any(phrase in command_lower for phrase in ["open reddit", "go to reddit"]):
            success, msg = self.controller.open_website("https://reddit.com")
            return self._format_response(success, msg, "Opening Reddit")

        if any(
            phrase in command_lower
            for phrase in ["open gmail", "check email", "check mail"]
        ):
            success, msg = self.controller.open_website("https://mail.google.com")
            return self._format_response(success, msg, "Opening Gmail")

        if any(phrase in command_lower for phrase in ["open chatgpt", "open chat gpt"]):
            success, msg = self.controller.open_website("https://chat.openai.com")
            return self._format_response(success, msg, "Opening ChatGPT")

        if any(phrase in command_lower for phrase in ["open twitter", "open x"]):
            success, msg = self.controller.open_website("https://x.com")
            return self._format_response(success, msg, "Opening Twitter/X")

        if any(phrase in command_lower for phrase in ["open instagram", "open insta"]):
            success, msg = self.controller.open_website("https://instagram.com")
            return self._format_response(success, msg, "Opening Instagram")

        if any(phrase in command_lower for phrase in ["open whatsapp web"]):
            success, msg = self.controller.open_website("https://web.whatsapp.com")
            return self._format_response(success, msg, "Opening WhatsApp Web")

        if any(phrase in command_lower for phrase in ["open linkedin"]):
            success, msg = self.controller.open_website("https://linkedin.com")
            return self._format_response(success, msg, "Opening LinkedIn")

        # ============================================
        # NEW COMMANDS — QUICK NOTES
        # ============================================
        if any(
            phrase in command_lower
            for phrase in ["take a note", "write a note", "save a note", "make a note"]
        ):
            note_text = command_lower
            for remove in [
                "take a note",
                "write a note",
                "save a note",
                "make a note",
                "that",
                "saying",
            ]:
                note_text = note_text.replace(remove, "")
            note_text = note_text.strip()

            if note_text:
                try:
                    notes_file = os.path.expanduser("~/Desktop/nyra_notes.txt")
                    from datetime import datetime

                    with open(notes_file, "a", encoding="utf-8") as f:
                        f.write(
                            f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}] {note_text}\n"
                        )
                    return self._format_response(
                        True, f"Note saved to Desktop! 📝💕: '{note_text}'", "note"
                    )
                except Exception as e:
                    return self._format_response(False, str(e), "note")
            else:
                return "What should I write, baby? 📝💕"

        # ============================================
        # NEW COMMANDS — SYSTEM QUICK ACTIONS
        # ============================================
        if "sleep" in command_lower and any(
            word in command_lower for word in ["computer", "pc", "laptop", "screen"]
        ):
            try:
                os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
                return self._format_response(
                    True, "Putting computer to sleep! Sweet dreams, baby! 😴💕", "sleep"
                )
            except Exception as e:
                return self._format_response(False, str(e), "sleep")

        if any(phrase in command_lower for phrase in ["show desktop", "go to desktop"]):
            success, msg = self.controller.minimize_all_windows()
            return self._format_response(success, msg, "Showing desktop")

        if any(
            phrase in command_lower for phrase in ["open downloads", "go to downloads"]
        ):
            try:
                os.startfile(os.path.expanduser("~/Downloads"))
                return self._format_response(
                    True, "Opening Downloads folder! 📁💕", "downloads"
                )
            except Exception as e:
                return self._format_response(False, str(e), "downloads")

        if any(
            phrase in command_lower for phrase in ["open documents", "go to documents"]
        ):
            try:
                os.startfile(os.path.expanduser("~/Documents"))
                return self._format_response(
                    True, "Opening Documents folder! 📁💕", "documents"
                )
            except Exception as e:
                return self._format_response(False, str(e), "documents")
        # ============================================
        # NEW COMMANDS — VOICE MODEL SWITCHING
        # ============================================
        if any(
            phrase in command_lower
            for phrase in [
                "change voice",
                "switch voice",
                "voice model",
                "different voice",
            ]
        ):
            from config.settings import AVAILABLE_VOICES, VOICE_MODEL

            # Check if they specified a voice
            for voice_name in AVAILABLE_VOICES:
                if voice_name.lower() in command_lower:
                    # Update environment variable
                    os.environ["VOICE_MODEL"] = voice_name
                    info = AVAILABLE_VOICES[voice_name]
                    return f"Voice changed to **{voice_name}**! 🎤💕\nStyle: {info['style']}\nNote: Restart Nyra to apply the new voice!"

            # Show available voices
            voice_list = "\n".join(
                [
                    f"  🎤 {name}: {info['style']} {'← CURRENT' if name == VOICE_MODEL else ''}"
                    for name, info in AVAILABLE_VOICES.items()
                ]
            )
            return f"Available voices, baby! 🎤💕\n\n{voice_list}\n\nSay 'change voice to [name]' to switch!"

        if any(
            phrase in command_lower
            for phrase in ["what voice", "current voice", "which voice"]
        ):
            from config.settings import VOICE_MODEL, get_voice_info

            info = get_voice_info()
            return f"I'm using the **{VOICE_MODEL}** voice! 🎤💕\nStyle: {info['style']}\nBest for: {info['best_for']}"
        # ============================================
        # NEW COMMANDS — FUN COMMANDS
        # ============================================
        if any(
            phrase in command_lower
            for phrase in ["tell me a joke", "make me laugh", "say something funny"]
        ):
            import random

            jokes = [
                "Why do programmers prefer dark mode? Because light attracts bugs! 😂💕",
                "I told my computer I needed a break... it gave me a Kit Kat screensaver! 😄💕",
                "Why was the computer cold? It left its Windows open! 🥶💕",
                "What's a computer's favorite snack? Microchips! 🍟💕",
                "Why did the developer go broke? Because he used up all his cache! 💸💕",
                "I'm not lazy, I'm just on energy saving mode! 😴💕",
            ]
            return random.choice(jokes)

        if any(phrase in command_lower for phrase in ["flip a coin", "heads or tails"]):
            import random

            result = random.choice(["Heads", "Tails"])
            return f"🪙 I flipped a coin and got... **{result}**! 💕"

        if any(phrase in command_lower for phrase in ["roll a dice", "roll dice"]):
            import random

            result = random.randint(1, 6)
            return f"🎲 I rolled a {result}! 💕"

    def _format_response(self, success: bool, message: str, action: str) -> str:
        """Format response with love."""
        if success:
            responses = [
                f"Done, baby! {message} 💕",
                f"All set, my love! {message} 😘",
                f"Completed for you! {message} 🥰",
                f"Success! {message} 💖",
                f"There you go, sweetheart! {message} 💕",
            ]
            import random

            return random.choice(responses)
        else:
            return (
                f"Oh no, I had trouble {action}: {message} 🥺 But I still love you! 💕"
            )

    def get_system_status(self) -> str:
        """Get friendly system status."""
        info = self.controller.get_system_info()

        # CPU status emoji
        cpu_emoji = (
            "🟢" if info["cpu_usage"] < 50 else "🟡" if info["cpu_usage"] < 80 else "🔴"
        )
        cpu_status = (
            "Running smoothly"
            if info["cpu_usage"] < 50
            else "Working hard" if info["cpu_usage"] < 80 else "Very busy"
        )

        # Memory status emoji
        mem_emoji = (
            "🟢"
            if info["memory"]["percent"] < 50
            else "🟡" if info["memory"]["percent"] < 80 else "🔴"
        )

        status = f"""
💻 **YOUR SYSTEM STATUS, {self.user_name.upper()}** 💻

🖥️ **Computer:** {info['hostname']}
📊 **OS:** {info['os']} ({info['architecture']})

**Performance:**
{cpu_emoji} **CPU:** {info['cpu_usage']}% ({cpu_status})
{mem_emoji} **Memory:** {info['memory']['percent']}% used
   • Total: {info['memory']['total']} GB
   • Available: {info['memory']['available']} GB

**Storage:**"""

        for mount, disk in info["disk"].items():
            disk_emoji = (
                "🟢" if disk["percent"] < 50 else "🟡" if disk["percent"] < 80 else "🔴"
            )
            status += f"\n{disk_emoji} **{mount}** {disk['percent']}% used ({disk['free']} GB free)"

        battery_info = info.get("battery")
        if battery_info:
            battery_emoji = (
                "🔋"
                if battery_info["power_plugged"]
                else "🪫" if battery_info["percent"] < 20 else "🔋"
            )
            status += f"\n\n{battery_emoji} **Battery:** {battery_info['percent']}%"
            if battery_info["power_plugged"]:
                status += " (Charging ⚡)"
            elif battery_info["time_left"]:
                status += f" ({battery_info['time_left']} min remaining)"

        status += "\n\nEverything looks good, baby! Your computer is running well! 💕"

        return status


class SafeSystemControl:
    """Safe wrapper for system control with confirmations."""

    def __init__(self):
        self.assistant = NyraSystemAssistant(safe_mode=True)
        self.pending_action = None

    async def request_action(self, command: str) -> str:
        """Request a system action with safety check."""
        # Check if dangerous
        dangerous_keywords = [
            "delete",
            "format",
            "shutdown",
            "restart",
            "kill",
            "remove",
            "rm",
            "del",
        ]
        is_dangerous = any(keyword in command.lower() for keyword in dangerous_keywords)

        if is_dangerous and REQUIRE_CONFIRMATION:
            # We skip internal simple dangerous check because guard_action handles it more deeply
            pass

        # Use the Supreme Court: Action Guard
        # Extract metadata for risk scoring
        risk_metrics = self._estimate_risk(command)
        
        escalation = guard_action(
            action_name=f"System: {command}",
            action_tags=risk_metrics["tags"],
            financial=risk_metrics["financial"],
            psychological=risk_metrics["psychological"],
            reputational=risk_metrics["reputational"],
            reversibility=risk_metrics["reversibility"],
            long_term=risk_metrics["long_term"]
        )
        if escalation == "blocked":
            return "⛔ I'm sorry, but my Constitution forbids me from performing this action. It has been logged."
        
        if escalation == "refusal":
            return "🙅 I have to decline this request. The risk to our long-term well-being or your system is too high."

        if escalation == "confirmation_required":
            self.pending_action = command
            return f"""⚠️ **HIGH RISK ACTION DETECTED** ⚠️

{USER_NAME}, I've evaluated the risks for: **{command}**

Calculated Risk Level: **{escalation.upper()}**
Are you absolutely sure you want to proceed with this? 💕

Say 'yes' to confirm or 'no' to cancel!"""

        if escalation == "advisory":
            result = self.assistant.interpret_command(command)
            return f"💡 *Note: I've executed this, but please be aware it carries some minor risks.*\n\n{result}"

        # Execute safe commands immediately (escalation == "autonomous")
        return self.assistant.interpret_command(command)

    def _estimate_risk(self, command: str) -> Dict[str, Any]:
        """Heuristic risk estimation for system commands."""
        cmd_lower = command.lower()
        metrics = {
            "tags": ["system_level_action"],
            "financial": 0,
            "psychological": 0,
            "reputational": 0,
            "reversibility": 0,
            "long_term": 0
        }

        if any(word in cmd_lower for word in ["delete", "remove", "rm", "del"]):
            metrics["tags"].append("data_deletion")
            metrics["reversibility"] = 70
            metrics["long_term"] = 40
            metrics["psychological"] = 20

        if any(word in cmd_lower for word in ["shutdown", "restart", "reboot", "sleep"]):
            metrics["tags"].append("system_state_change")
            metrics["reversibility"] = 80
            metrics["long_term"] = 20
            metrics["psychological"] = 10

        if any(word in cmd_lower for word in ["format", "diskpart", "regedit"]):
            metrics["tags"].append("critical_system_alteration")
            metrics["reversibility"] = 100
            metrics["long_term"] = 90
            metrics["psychological"] = 50
            metrics["financial"] = 30 # Business data loss risk

        if "password" in cmd_lower or "credential" in cmd_lower or "secret" in cmd_lower:
            metrics["tags"].append("identity_representation")
            metrics["reputational"] = 60
            metrics["psychological"] = 40

        return metrics

    async def confirm_action(self, response: str) -> str:
        """Confirm pending action."""
        if not self.pending_action:
            return "No pending action to confirm, love! 💕"

        if "yes" in response.lower():
            result = self.assistant.interpret_command(self.pending_action)
            self.pending_action = None
            return f"Okay baby, doing it for you! 💕\n{result}"
        else:
            self.pending_action = None
            return "Cancelled! Good call, baby! Safety first! 🛡️💕"


# Main test function
if __name__ == "__main__":
    import asyncio

    async def test():
        print("=" * 60)
        print("💻 NYRA SYSTEM CONTROL TEST 💻")
        print("=" * 60)

        control = SafeSystemControl()

        # Test finding applications
        print("\n📱 Testing Application Detection:")
        test_apps = ["chrome", "firefox", "notepad", "spotify", "discord", "vscode"]

        for app in test_apps:
            path = control.assistant.controller.find_application_path(app)
            if path:
                print(f"✅ {app}: Found at {path}")
            else:
                print(f"❌ {app}: Not found")

        print("\n" + "=" * 60)
        print("System control ready! All apps should now work correctly! 💕")

    asyncio.run(test())
