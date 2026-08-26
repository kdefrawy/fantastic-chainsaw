from datetime import datetime, timezone
from ..core.checker import VerificationEngine
from ..core.compliance import ComplianceScreener
from ..core.documents import DocumentValidator
from ..core.workflow import WorkflowRunner


def generate_implementation_dashboard(output_path: str = None) -> str:
    engine = VerificationEngine()
    workflow_runner = WorkflowRunner()
    doc_validator = DocumentValidator()

    automation = workflow_runner.get_automation_profile()
    doc_summary = doc_validator.get_automation_summary()
    systems = workflow_runner.get_systems_required()

    lines = []

    lines.append("=" * 78)
    lines.append("DEXPRO — EXPORT AUTOMATION IMPLEMENTATION DASHBOARD")
    lines.append("=" * 78)
    lines.append(f"  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("CHECKLIST OVERVIEW")
    lines.append("-" * 78)

    phases = {}
    priorities = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    auto_levels = {}
    for item in engine.checklist:
        phase = item["phase"]
        phases[phase] = phases.get(phase, 0) + 1
        p = item["priority"]
        if p in priorities:
            priorities[p] += 1
        al = item["auto_level"]
        auto_levels[al] = auto_levels.get(al, 0) + 1

    lines.append(f"  Total Items: {len(engine.checklist)}")
    lines.append("")
    lines.append("  By Phase:")
    for phase, count in phases.items():
        lines.append(f"    {phase:45s} {count:3d} items")
    lines.append("")
    lines.append("  By Priority:")
    for p, count in priorities.items():
        bar = "#" * count
        lines.append(f"    {p:10s} {count:3d}  {bar}")
    lines.append("")
    lines.append("  By Automation Level:")
    for al, count in sorted(auto_levels.items(), key=lambda x: -x[1]):
        lines.append(f"    {al:10s} {count:3d}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("WORKFLOW AUTOMATION PROFILE")
    lines.append("-" * 78)
    lines.append(f"  Total Steps:        {automation['total_steps']}")
    lines.append(f"  Automated:          {automation['automated']}  ({automation['automation_pct']}%)")
    lines.append(f"  Manual Touchpoints: {automation['manual_touch_required']}")
    lines.append(f"  High-Risk Steps:    {automation['high_blocking_risk']}")
    lines.append("")
    lines.append("  Steps by Risk Level:")
    for risk, steps in automation["steps_by_risk"].items():
        if steps:
            lines.append(f"    {risk}:")
            for s in steps:
                lines.append(f"      - {s}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("DOCUMENT AUTOMATION PROFILE")
    lines.append("-" * 78)
    lines.append(f"  Total Document Types:  {doc_summary['total_document_types']}")
    lines.append(f"  Fully Automated:       {doc_summary['fully_automated']}")
    lines.append(f"  Average Automation:    {doc_summary['average_automation']}%")
    lines.append(f"  Signature Required:    {doc_summary['signature_required']}")
    lines.append("")
    lines.append(f"  {'Document':<35s} {'Auto%':>6s}  {'Signature':>10s}")
    lines.append(f"  {'-'*35} {'-'*6}  {'-'*10}")
    for doc in doc_summary["documents"]:
        auto_pct = f"{doc['auto_pct']*100:.0f}%" if doc["auto_pct"] <= 1 else f"{doc['auto_pct']:.0f}%"
        lines.append(f"  {doc['name']:<35s} {auto_pct:>6s}  {doc['signature']:>10s}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("SYSTEM INTEGRATIONS")
    lines.append("-" * 78)
    by_priority = {"Critical": [], "High": [], "Medium": [], "Low": []}
    for sys_info in engine.systems:
        p = sys_info["priority"]
        if p in by_priority:
            by_priority[p].append(sys_info)

    for priority in ["Critical", "High", "Medium", "Low"]:
        sys_list = by_priority[priority]
        if sys_list:
            lines.append(f"  [{priority.upper()}]")
            for s in sys_list:
                lines.append(f"    {s['system']:<30s} {s['type']:<12s} {s['method']}")
            lines.append("")

    lines.append("-" * 78)
    lines.append("IMPLEMENTATION TIMELINE")
    lines.append("-" * 78)
    total_weeks = 0
    for phase in engine.timeline:
        duration = phase["duration"]
        total_weeks = max(total_weeks, phase["end_week"])
        bar = "=" * (duration * 2)
        lines.append(f"  W{phase['start_week']:02d}-W{phase['end_week']:02d}  {bar}  {phase['phase']}")
    lines.append("")
    lines.append(f"  Total Duration: {total_weeks} weeks")
    lines.append("")

    lines.append("  Phase Details:")
    for phase in engine.timeline:
        lines.append(f"    {phase['phase']}")
        lines.append(f"      Duration:     Weeks {phase['start_week']}-{phase['end_week']} ({phase['duration']} weeks)")
        lines.append(f"      Deliverables: {phase['deliverables']}")
        lines.append(f"      Success:      {phase['success_criteria']}")
        if phase.get("dependencies"):
            lines.append(f"      Dependencies: {phase['dependencies']}")
        if phase.get("risk"):
            lines.append(f"      Risk:         {phase['risk']}")
        lines.append("")

    critical_items = engine.get_critical_items()
    if critical_items:
        lines.append("-" * 78)
        lines.append("CRITICAL PATH ITEMS")
        lines.append("-" * 78)
        for item in critical_items:
            lines.append(f"  [{item['auto_level'].upper():6s}] {item['task']}")
            if item.get("notes"):
                lines.append(f"           {item['notes']}")
        lines.append("")

    lines.append("=" * 78)
    lines.append("END OF IMPLEMENTATION DASHBOARD")
    lines.append(f"Generated by DEXPRO Automation System | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("=" * 78)

    content = "\n".join(lines)

    if output_path:
        with open(output_path, "w") as f:
            f.write(content)

    return content
