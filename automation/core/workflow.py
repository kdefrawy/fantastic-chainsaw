import json
from pathlib import Path
from datetime import datetime, timezone

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class WorkflowRunner:
    def __init__(self):
        with open(CONFIG_DIR / "workflow.json") as f:
            self.steps = json.load(f)

    def run_workflow(self, shipment: dict) -> dict:
        completed = set(shipment.get("completed_steps", []))
        report = {
            "shipment_ref": shipment.get("reference", "UNKNOWN"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_steps": len(self.steps),
            "completed_count": 0,
            "pending_count": 0,
            "blocked_count": 0,
            "steps": [],
            "next_action": None,
            "blocking_steps": [],
        }

        for step in self.steps:
            touchpoint = step["touchpoint"]
            is_completed = touchpoint in completed
            step_result = {
                "step": step["step"],
                "touchpoint": touchpoint,
                "description": step["description"],
                "auto": step["auto"],
                "manual_touch": step["manual_touch"],
                "blocking_risk": step["blocking_risk"],
                "systems": step["systems"],
                "status": "COMPLETED" if is_completed else "PENDING",
            }

            if is_completed:
                report["completed_count"] += 1
            else:
                report["pending_count"] += 1
                if step["blocking_risk"] in ("High", "Critical"):
                    step_result["status"] = "BLOCKED"
                    report["blocked_count"] += 1
                    report["blocking_steps"].append(touchpoint)

            report["steps"].append(step_result)

        pending = [s for s in report["steps"] if s["status"] in ("PENDING", "BLOCKED")]
        if pending:
            report["next_action"] = {
                "step": pending[0]["step"],
                "touchpoint": pending[0]["touchpoint"],
                "auto": pending[0]["auto"],
                "requires_manual": bool(pending[0]["manual_touch"]),
            }

        return report

    def get_automation_profile(self) -> dict:
        total = len(self.steps)
        auto_count = sum(1 for s in self.steps if s["auto"] == "Auto")
        manual_touch = sum(1 for s in self.steps if s["manual_touch"])
        high_risk = sum(1 for s in self.steps if s["blocking_risk"] in ("High", "Critical"))

        return {
            "total_steps": total,
            "automated": auto_count,
            "automation_pct": round(auto_count / total * 100, 1) if total else 0,
            "manual_touch_required": manual_touch,
            "high_blocking_risk": high_risk,
            "steps_by_risk": {
                "Critical": [s["touchpoint"] for s in self.steps if s["blocking_risk"] == "Critical"],
                "High": [s["touchpoint"] for s in self.steps if s["blocking_risk"] == "High"],
                "Medium": [s["touchpoint"] for s in self.steps if s["blocking_risk"] == "Medium"],
                "Low": [s["touchpoint"] for s in self.steps if s["blocking_risk"] == "Low"],
            },
        }

    def get_systems_required(self) -> list:
        systems = set()
        for step in self.steps:
            for sys in step["systems"].split(", "):
                systems.add(sys.strip())
        return sorted(systems)
