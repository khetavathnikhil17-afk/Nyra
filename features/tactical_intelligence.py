"""
TACTICAL INTELLIGENCE SYSTEM
Cortana-inspired strategic assistant capabilities for Nyra
"""

import json
import os
import platform
import re
import statistics
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from core.action_guard import guard_action

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import psutil


@dataclass
class TacticalTask:
    id: str
    title: str
    priority: str  # critical, high, medium, low
    status: str  # pending, active, completed, blocked
    deadline: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    estimated_focus_minutes: int = 30


@dataclass
class SystemStatus:
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    battery_percent: Optional[float]
    network_active: bool
    uptime_hours: float
    active_processes: int
    alerts: List[str]


@dataclass
class PatternInsight:
    insight_type: str  # productivity, mood, habit, timing
    description: str
    confidence: float
    recommendation: str
    data_points: int


class TacticalIntelligenceSystem:
    """
    Strategic assistant layer inspired by Cortana's capabilities.
    Provides tactical analysis, system awareness, and predictive intelligence.
    """

    def __init__(self, user_name: str, data_dir: str = "data/tactical_data"):
        self.user_name = user_name
        self.data_dir = Path(data_dir)
        if self.data_dir.exists() and self.data_dir.is_file():
            backup = self.data_dir.with_name(self.data_dir.name + ".json.bak")
            self.data_dir.rename(backup)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.tasks_file = self.data_dir / "tasks.json"
        self.patterns_file = self.data_dir / "patterns.json"
        self.briefings_file = self.data_dir / "briefings.json"

        self.tasks: List[TacticalTask] = []
        self.patterns: List[PatternInsight] = []
        self.briefings: List[Dict] = []
        self.mode = "companion"  # companion, tactical, hybrid
        self.command_history: List[Dict] = []

        self.load_data()

    # ============================================================
    # SYSTEM AWARENESS
    # ============================================================

    def get_system_status(self) -> SystemStatus:
        """Real-time system resource monitoring"""
        alerts = []

        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory().percent
        disk = psutil.disk_usage("/").percent

        if cpu > 85:
            alerts.append(f"High CPU usage: {cpu}%")
        if mem > 85:
            alerts.append(f"High memory usage: {mem}%")
        if disk > 90:
            alerts.append(f"Disk space critical: {disk}% used")

        # Battery (if laptop)
        battery = psutil.sensors_battery()
        battery_pct = battery.percent if battery else None
        if battery_pct and battery_pct < 20:
            alerts.append(f"Low battery: {battery_pct}%")

        # Network
        net = psutil.net_io_counters()
        network_active = net.bytes_sent > 0 or net.bytes_recv > 0

        # Uptime
        boot_time = datetime.fromtimestamp(psutil.boot_time())
        uptime_hours = (datetime.now() - boot_time).total_seconds() / 3600

        return SystemStatus(
            cpu_percent=cpu,
            memory_percent=mem,
            disk_percent=disk,
            battery_percent=battery_pct,
            network_active=network_active,
            uptime_hours=round(uptime_hours, 1),
            active_processes=len(psutil.pids()),
            alerts=alerts,
        )

    def get_active_applications(self) -> List[str]:
        """Get currently running applications (top resource users)"""
        processes = []
        for proc in psutil.process_iter(["name", "cpu_percent", "memory_percent"]):
            try:
                if proc.info["cpu_percent"] > 1 or proc.info["memory_percent"] > 1:
                    processes.append(proc.info["name"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return list(set(processes))[:10]

    # ============================================================
    # TACTICAL TASK MANAGEMENT
    # ============================================================

    def add_task(
        self,
        title: str,
        priority: str = "medium",
        deadline: Optional[str] = None,
        tags: Optional[List[str]] = None,
        focus_minutes: int = 30,
    ) -> str:
        """Add a tactical task"""
        task_id = f"task_{len(self.tasks) + 1:04d}"
        task = TacticalTask(
            id=task_id,
            title=title,
            priority=priority,
            status="pending",
            deadline=deadline,
            tags=tags or [],
            estimated_focus_minutes=focus_minutes,
        )
        self.tasks.append(task)
        self.save_data()
        return task_id

    def update_task_status(self, task_id: str, status: str):
        """Update task status"""
        for task in self.tasks:
            if task.id == task_id:
                task.status = status
                self.save_data()
                break

    def get_priority_tasks(self, limit: int = 5) -> List[TacticalTask]:
        """Get tasks sorted by priority"""
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        active = [t for t in self.tasks if t.status in ["pending", "active"]]
        return sorted(active, key=lambda t: priority_order.get(t.priority, 4))[:limit]

    # ============================================================
    # PREDICTIVE ANALYTICS
    # ============================================================

    def analyze_patterns(
        self,
        mood_entries: List[Dict],
        message_timestamps: List[str],
        task_completion_data: List[Dict],
    ) -> List[PatternInsight]:
        """Detect patterns in behavior, productivity, and mood"""
        insights = []

        # 1. Optimal productivity windows
        if message_timestamps:
            hours = [datetime.fromisoformat(ts).hour for ts in message_timestamps]
            if hours:
                peak_hour = max(set(hours), key=hours.count)
                insights.append(
                    PatternInsight(
                        insight_type="timing",
                        description=f"Peak activity detected around {peak_hour}:00",
                        confidence=min(0.9, len(hours) / 50),
                        recommendation=f"Schedule focused work around {peak_hour}:00 for optimal results",
                        data_points=len(hours),
                    )
                )

        # 2. Mood-Productivity correlation
        if mood_entries and task_completion_data:
            positive_moods = sum(
                1 for m in mood_entries if m.get("mood_score", 0) > 0.2
            )
            completion_rate = (
                sum(1 for t in task_completion_data if t.get("status") == "completed")
                / len(task_completion_data)
                if task_completion_data
                else 0
            )

            if positive_moods / len(mood_entries) > 0.6 and completion_rate > 0.7:
                insights.append(
                    PatternInsight(
                        insight_type="productivity",
                        description="High positive mood correlates with strong task completion",
                        confidence=0.75,
                        recommendation="Maintain current routine. Consider mood-boosting activities before important tasks.",
                        data_points=len(mood_entries),
                    )
                )

        # 3. Burnout/Overwork detection
        if message_timestamps:
            recent = [datetime.fromisoformat(ts) for ts in message_timestamps[-7:]]
            if len(recent) >= 2:
                hours_active = sum(1 for ts in recent if ts.hour < 6 or ts.hour > 22)
                if hours_active > 3:
                    insights.append(
                        PatternInsight(
                            insight_type="habit",
                            description="Frequent late-night/early-morning activity detected",
                            confidence=0.8,
                            recommendation="Consider adjusting sleep schedule. Sustained irregular hours impact cognitive performance.",
                            data_points=len(recent),
                        )
                    )

        self.patterns = insights
        self.save_data()
        return insights

    # ============================================================
    # TACTICAL BRIEFINGS
    # ============================================================

    def generate_daily_briefing(self, context: Dict) -> str:
        """Generate Cortana-style tactical briefing"""
        # 🛡️ Action Guard: Assess briefing risk
        escalation = guard_action(
            action_name="Tactical Briefing",
            action_tags=["briefing", "psychological_influence"],
            psychological=20,
            reputational=10
        )
        
        if escalation in ["blocked", "refusal"]:
            return "🙅 Tactical briefing suppressed by security protocols."

        system_status = self.get_system_status()
        priority_tasks = self.get_priority_tasks(3)
        patterns = self.patterns[:2]

        lines = []
        lines.append("=" * 60)
        lines.append(f"TACTICAL BRIEFING - {datetime.now().strftime('%B %d, %Y')}")
        lines.append("=" * 60)
        lines.append("")

        # System status
        lines.append("🖥️ SYSTEM STATUS:")
        lines.append(
            f"   CPU: {system_status.cpu_percent}% | MEM: {system_status.memory_percent}% | DISK: {system_status.disk_percent}%"
        )
        if system_status.battery_percent:
            lines.append(
                f"   Battery: {system_status.battery_percent}% | Uptime: {system_status.uptime_hours}h"
            )
        if system_status.alerts:
            for alert in system_status.alerts:
                lines.append(f"   ⚠️ {alert}")
        lines.append("")

        # Priority objectives
        lines.append("🎯 PRIORITY OBJECTIVES:")
        if priority_tasks:
            for task in priority_tasks:
                icon = (
                    "🔴"
                    if task.priority == "critical"
                    else "🟡" if task.priority == "high" else "🟢"
                )
                lines.append(f"   {icon} {task.title} [{task.priority.upper()}]")
        else:
            lines.append("   No active priorities. System optimal.")
        lines.append("")

        # Intelligence insights
        if patterns:
            lines.append("📊 INTELLIGENCE INSIGHTS:")
            for p in patterns:
                lines.append(f"   • {p.description}")
                lines.append(f"     → {p.recommendation}")
            lines.append("")

        # Readiness status
        mood = context.get("dominant_mood", "stable")
        energy = context.get("energy_level", "optimal")
        lines.append("✅ OPERATOR READINESS:")
        lines.append(f"   Mood baseline: {mood}")
        lines.append(f"   Energy projection: {energy}")
        lines.append(
            f"   Recommendation: {'Proceed with scheduled objectives.' if energy == 'optimal' else 'Consider pacing. Hydrate and rest between tasks.'}"
        )
        lines.append("")
        lines.append("=" * 60)

        briefing_text = "\n".join(lines)

        # Save briefing
        self.briefings.append(
            {
                "date": datetime.now().isoformat(),
                "text": briefing_text,
                "context": context,
            }
        )
        self.save_data()

        return briefing_text

    # ============================================================
    # COMMAND INTERFACE
    # ============================================================

    def process_command(self, command: str) -> Tuple[bool, str]:
        """Parse and execute tactical commands"""
        cmd = command.lower().strip()

        # 🛡️ Action Guard: Assess command risk
        escalation = guard_action(
            action_name=f"Tactical: {cmd}",
            action_tags=["tactical_command"],
            psychological=10
        )
        if escalation in ["blocked", "refusal"]:
            return True, "🙅 Tactical command refused by security layer."

        # System commands
        if cmd in ["system status", "status report", "sys stat"]:
            status = self.get_system_status()
            response = f"System nominal. CPU {status.cpu_percent}%, Memory {status.memory_percent}%, Disk {status.disk_percent}%."
            if status.alerts:
                response += f" Alerts: {', '.join(status.alerts)}"
            return True, response

        elif cmd in ["active apps", "running processes", "what's running"]:
            apps = self.get_active_applications()
            return True, f"Active applications: {', '.join(apps[:5])}"

        # Task commands
        elif cmd.startswith("add task "):
            task_name = cmd.replace("add task ", "").strip()
            task_id = self.add_task(task_name, priority="medium")
            return True, f"Task logged: '{task_name}' (ID: {task_id})"

        elif cmd.startswith("priority "):
            task_name = cmd.replace("priority ", "").strip()
            task_id = self.add_task(task_name, priority="high")
            return True, f"High priority task set: '{task_name}'"

        elif cmd in ["show tasks", "task list", "objectives"]:
            tasks = self.get_priority_tasks(5)
            if not tasks:
                return True, "No active tasks in queue."
            response = "Active objectives:\n"
            for t in tasks:
                response += f"  • [{t.priority.upper()}] {t.title}\n"
            return True, response

        # Briefing commands
        elif cmd in [
            "daily briefing",
            "tactical briefing",
            "brief me",
            "morning report",
        ]:
            briefing = self.generate_daily_briefing(
                {"dominant_mood": "stable", "energy_level": "optimal"}
            )
            return True, briefing

        elif cmd in ["system optimize", "optimize", "clean up"]:
            # Simulated optimization guidance
            return (
                True,
                "Running optimization protocol: Close unused applications, clear temporary files, restart if uptime exceeds 48 hours. Proceed?",
            )

        # Mode switching
        elif cmd in ["tactical mode", "assistant mode", "switch to tactical"]:
            self.mode = "tactical"
            return True, "Tactical mode engaged. Awaiting commands."

        elif cmd in ["companion mode", "girlfriend mode", "switch to companion"]:
            self.mode = "companion"
            return True, "Companion mode restored. I'm here for you."

        elif cmd in ["hybrid mode", "balanced mode"]:
            self.mode = "hybrid"
            return (
                True,
                "Hybrid mode active. Tactical assistance with companion warmth.",
            )

        self.command_history.append(
            {
                "command": command,
                "timestamp": datetime.now().isoformat(),
                "mode": self.mode,
            }
        )

        return (
            False,
            "Command not recognized. Try: 'system status', 'daily briefing', 'add task [name]', 'tactical mode'",
        )

    # ============================================================
    # DATA MANAGEMENT
    # ============================================================

    def save_data(self):
        """Save all tactical data"""
        with open(self.tasks_file, "w") as f:
            json.dump([asdict(t) for t in self.tasks], f, indent=2)

        with open(self.patterns_file, "w") as f:
            json.dump([asdict(p) for p in self.patterns], f, indent=2)

        with open(self.briefings_file, "w") as f:
            json.dump(self.briefings[-30:], f, indent=2)  # Keep last 30

    def load_data(self):
        """Load tactical data"""
        if self.tasks_file.exists():
            with open(self.tasks_file, "r") as f:
                data = json.load(f)
                # Filter out unexpected keys like 'date'
                self.tasks = []
                for t in data:
                    # Map 'date' to 'created_at' if it exists and created_at doesn't
                    if "date" in t and "created_at" not in t:
                        t["created_at"] = t.pop("date")
                    
                    # Ensure required arguments exist
                    if "id" not in t:
                        import uuid
                        t["id"] = str(uuid.uuid4())[:8]
                    if "title" not in t:
                        t["title"] = "Untitled Task"
                    if "priority" not in t:
                        t["priority"] = "medium"
                    if "status" not in t:
                        t["status"] = "pending"

                    # keep only keys that match the dataclass
                    valid_keys = {f.name for f in TacticalTask.__dataclass_fields__.values()}
                    filtered = {k: v for k, v in t.items() if k in valid_keys}
                    self.tasks.append(TacticalTask(**filtered))

        if self.patterns_file.exists():
            with open(self.patterns_file, "r") as f:
                self.patterns = [PatternInsight(**p) for p in json.load(f)]

        if self.briefings_file.exists():
            with open(self.briefings_file, "r") as f:
                self.briefings = json.load(f)


# Global instance
_tactical_system: Optional[TacticalIntelligenceSystem] = None


def get_tactical_system(user_name: str = "User") -> TacticalIntelligenceSystem:
    global _tactical_system
    if _tactical_system is None:
        _tactical_system = TacticalIntelligenceSystem(user_name)
    return _tactical_system
