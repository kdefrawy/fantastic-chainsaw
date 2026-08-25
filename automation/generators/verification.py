from datetime import datetime, timezone
from ..core.checker import VerificationEngine
from ..core.compliance import ComplianceScreener
from ..core.documents import DocumentValidator
from ..core.workflow import WorkflowRunner


STATUS_ICONS = {
    "PASS": "[PASS]",
    "FAIL": "[FAIL]",
    "OK": "[OK]",
    "MISSING": "[MISSING]",
    "CLEAR": "[CLEAR]",
    "HIT": "[HIT]",
    "BLOCKED": "[BLOCKED]",
    "PENDING": "[PENDING]",
    "COMPLETED": "[DONE]",
    "NOT_APPLICABLE": "[N/A]",
    "NOT_REQUIRED": "[N/A]",
    "EXTRA": "[EXTRA]",
    "PROVIDED": "[OK]",
    "REQUIRES_SCREENING": "[REVIEW]",
    "REQUIRES_VERIFICATION": "[REVIEW]",
    "REQUIRES_CHECK": "[REVIEW]",
    "REQUIRES_CLASSIFICATION": "[REVIEW]",
    "REQUIRES_EXTERNAL": "[REVIEW]",
    "REQUIRES_MANUAL": "[MANUAL]",
    "UNCLASSIFIED": "[UNCLASSIFIED]",
    "CONTROLLED": "[CONTROLLED]",
    "CLASSIFIED": "[CLASSIFIED]",
    "FLAGGED": "[FLAGGED]",
    "EMBARGOED": "[EMBARGOED]",
    "INCOMPLETE": "[INCOMPLETE]",
    "MISSING_DATA": "[MISSING]",
    "READY": "[READY]",
    "PENDING_REVIEW": "[REVIEW]",
}


def _icon(status):
    return STATUS_ICONS.get(status, f"[{status}]")


def generate_verification_sheet(shipment: dict, output_path: str = None) -> str:
    engine = VerificationEngine()
    screener = ComplianceScreener()
    doc_validator = DocumentValidator()
    workflow_runner = WorkflowRunner()

    verification = engine.verify_shipment(shipment)
    compliance = screener.screen_shipment(shipment)
    doc_report = doc_validator.validate_document_pack(shipment)
    wf_report = workflow_runner.run_workflow(shipment)

    lines = []

    lines.append("=" * 78)
    lines.append("DEXPRO — EXPORT SHIPMENT VERIFICATION SHEET")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"  Reference:    {shipment.get('reference', 'N/A')}")
    lines.append(f"  Product:      {shipment.get('product', 'N/A')}")
    lines.append(f"  HS Code:      {shipment.get('hs_code', 'N/A')}")
    lines.append(f"  Destination:  {shipment.get('destination', 'N/A')}")
    lines.append(f"  Incoterm:     {shipment.get('incoterm', 'N/A')}")
    lines.append(f"  Value:        {shipment.get('currency', 'USD')} {shipment.get('value', 0):,.2f}")
    lines.append(f"  Weight:       {shipment.get('weight_kg', 0):,.1f} kg")
    lines.append(f"  Generated:    {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("")

    overall = verification["overall_status"]
    lines.append(f"  OVERALL STATUS: {_icon(overall)} {overall}")
    lines.append("")

    if verification["blocking_issues"]:
        lines.append("-" * 78)
        lines.append("BLOCKING ISSUES")
        lines.append("-" * 78)
        for issue in verification["blocking_issues"]:
            lines.append(f"  [FAIL] {issue}")
        lines.append("")

    lines.append("-" * 78)
    lines.append("SECTION 1 — PRODUCT DATA VERIFICATION")
    lines.append("-" * 78)
    product_checks = verification["checks"].get("product_data", {})
    for field, check in product_checks.items():
        lines.append(f"  {_icon(check['status'])} {field:20s} : {check.get('value', 'N/A')}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("SECTION 2 — COMPLIANCE SCREENING")
    lines.append("-" * 78)
    for layer_name, result in compliance["layers"].items():
        blocking_tag = " [BLOCKING]" if result["blocked"] else ""
        lines.append(f"  {_icon(result['status'])} {layer_name}{blocking_tag}")
        lines.append(f"         {result['reason']}")
    lines.append("")
    if compliance["requires_escalation"]:
        lines.append("  ESCALATION REQUIRED:")
        for esc in compliance["requires_escalation"]:
            lines.append(f"    -> {esc['layer']} -> {esc['escalation_to']}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("SECTION 3 — DOCUMENT PACK VERIFICATION")
    lines.append("-" * 78)
    lines.append(f"  Required: {doc_report['required_count']}  |  Provided: {doc_report['provided_count']}  |  Missing: {doc_report['missing_count']}")
    lines.append(f"  Document pack complete: {'YES' if doc_report['complete'] else 'NO'}")
    lines.append("")
    for doc_name, doc_info in doc_report["documents"].items():
        lines.append(f"  {_icon(doc_info['status'])} {doc_name}")
        if doc_info.get("validations"):
            for v in doc_info["validations"]:
                lines.append(f"         {_icon(v['status'])} {v['rule']}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("SECTION 4 — WORKFLOW STATUS")
    lines.append("-" * 78)
    lines.append(f"  Steps: {wf_report['total_steps']}  |  Completed: {wf_report['completed_count']}  |  Pending: {wf_report['pending_count']}  |  Blocked: {wf_report['blocked_count']}")
    lines.append("")
    for step in wf_report["steps"]:
        risk_tag = ""
        if step["blocking_risk"] in ("High", "Critical"):
            risk_tag = f" [{step['blocking_risk'].upper()} RISK]"
        lines.append(f"  {_icon(step['status'])} Step {step['step']:2d}: {step['touchpoint']}{risk_tag}")
        if step["manual_touch"]:
            lines.append(f"           Manual: {step['manual_touch']}")
    lines.append("")

    if wf_report["next_action"]:
        na = wf_report["next_action"]
        lines.append(f"  NEXT ACTION: Step {na['step']} — {na['touchpoint']}")
        lines.append(f"               Auto: {na['auto']}  |  Manual required: {'Yes' if na['requires_manual'] else 'No'}")
    lines.append("")

    lines.append("-" * 78)
    lines.append("SECTION 5 — PARTIES")
    lines.append("-" * 78)
    parties = shipment.get("parties", {})
    if parties:
        for role, name in parties.items():
            lines.append(f"  {role:20s} : {name}")
    else:
        lines.append("  [FAIL] No party data provided")
    lines.append("")

    lines.append("=" * 78)
    lines.append("END OF VERIFICATION SHEET")
    lines.append(f"Generated by DEXPRO Automation System | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("=" * 78)

    content = "\n".join(lines)

    if output_path:
        with open(output_path, "w") as f:
            f.write(content)

    return content
