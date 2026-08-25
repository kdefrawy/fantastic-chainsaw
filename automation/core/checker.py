import json
from pathlib import Path
from datetime import datetime, timezone


CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _load(name):
    with open(CONFIG_DIR / f"{name}.json") as f:
        return json.load(f)


class VerificationEngine:
    def __init__(self):
        self.checklist = _load("checklist")
        self.workflow = _load("workflow")
        self.documents = _load("documents")
        self.screening = _load("screening")
        self.systems = _load("systems")
        self.timeline = _load("timeline")

    def verify_shipment(self, shipment: dict) -> dict:
        results = {
            "shipment_ref": shipment.get("reference", "UNKNOWN"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "product": shipment.get("product", ""),
            "destination": shipment.get("destination", ""),
            "incoterm": shipment.get("incoterm", ""),
            "value": shipment.get("value", 0),
            "currency": shipment.get("currency", "USD"),
            "checks": {},
            "documents": {},
            "compliance": {},
            "workflow_status": {},
            "overall_status": "PENDING",
            "blocking_issues": [],
            "warnings": [],
        }

        self._check_product_data(shipment, results)
        self._check_documents(shipment, results)
        self._check_compliance(shipment, results)
        self._check_workflow(shipment, results)
        self._determine_overall_status(results)

        return results

    def _check_product_data(self, shipment, results):
        required_fields = [
            "reference", "product", "destination", "incoterm",
            "value", "currency", "hs_code", "weight_kg",
        ]
        checks = {}
        for field in required_fields:
            present = bool(shipment.get(field))
            checks[field] = {"status": "PASS" if present else "FAIL", "value": shipment.get(field)}
            if not present:
                results["blocking_issues"].append(f"Missing required field: {field}")
        results["checks"]["product_data"] = checks

    def _check_documents(self, shipment, results):
        provided_docs = set(shipment.get("documents_provided", []))
        required_docs = self._determine_required_documents(shipment)

        doc_status = {}
        for doc_info in self.documents:
            doc_name = doc_info["document"]
            required = doc_name in required_docs
            provided = doc_name in provided_docs

            status = "NOT_REQUIRED"
            if required and provided:
                status = "PROVIDED"
            elif required and not provided:
                status = "MISSING"
                results["blocking_issues"].append(f"Missing required document: {doc_name}")

            doc_status[doc_name] = {
                "required": required,
                "provided": provided,
                "status": status,
                "auto_pct": doc_info["auto_pct"],
                "validation_rules": doc_info["validation_rules"],
                "signature_required": doc_info["signature_req"] == "Yes",
            }
        results["documents"] = doc_status

    def _determine_required_documents(self, shipment):
        required = {"Commercial Invoice", "Packing List", "Export Customs Declaration"}

        destination = shipment.get("destination", "").upper()
        product = shipment.get("product", "").lower()
        incoterm = shipment.get("incoterm", "").upper()

        if incoterm in ("CIF", "CIP"):
            required.add("Insurance Certificate")

        if shipment.get("lc_required"):
            required.add("L/C Document Pack")

        if shipment.get("certificate_of_origin_required", True):
            required.add("Certificate of Origin")

        required.add("Shipper's Letter of Instruction")
        required.add("Bill of Lading / AWB")

        if shipment.get("dangerous_goods"):
            required.add("Dangerous Goods Declaration")

        if shipment.get("phytosanitary_required"):
            required.add("Phytosanitary Certificate")

        if shipment.get("export_license_required"):
            required.add("Export License")

        eu_countries = {
            "DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "FI", "IE",
            "GR", "SK", "SI", "LT", "LV", "EE", "CY", "MT", "LU", "HR",
            "BG", "RO", "CZ", "DK", "SE", "PL", "HU",
        }
        if destination in eu_countries and shipment.get("preferential_origin"):
            required.add("EUR.1 / Form A")

        return required

    def _check_compliance(self, shipment, results):
        compliance = {}
        for layer in self.screening:
            layer_name = layer["layer"]
            check = {
                "blocking": layer["blocking"] == "Yes",
                "threshold": layer["threshold"],
                "escalation": layer["escalation"],
                "status": "PENDING",
                "details": "",
            }

            if layer_name == "Sanctions & Denied Parties":
                parties = shipment.get("parties", {})
                if not parties:
                    check["status"] = "FAIL"
                    check["details"] = "No party data provided for screening"
                    if check["blocking"]:
                        results["blocking_issues"].append("Sanctions screening: no party data")
                else:
                    check["status"] = "REQUIRES_SCREENING"
                    check["details"] = f"Parties to screen: {', '.join(parties.keys())}"

            elif layer_name == "Export Control Classification":
                eccn = shipment.get("eccn")
                if eccn:
                    check["status"] = "CLASSIFIED"
                    check["details"] = f"ECCN: {eccn}"
                elif shipment.get("hs_code"):
                    check["status"] = "REQUIRES_CLASSIFICATION"
                    check["details"] = "HS code provided, ECCN classification needed"
                else:
                    check["status"] = "FAIL"
                    check["details"] = "No product classification data"
                    if check["blocking"]:
                        results["blocking_issues"].append("Export control: no classification")

            elif layer_name == "End-Use / End-User Verification":
                end_user = shipment.get("parties", {}).get("consignee")
                if end_user:
                    check["status"] = "REQUIRES_VERIFICATION"
                    check["details"] = f"End-user: {end_user}"
                else:
                    check["status"] = "FAIL"
                    check["details"] = "No end-user information"
                    if check["blocking"]:
                        results["blocking_issues"].append("End-use verification: no end-user data")

            elif layer_name == "Country Embargo Check":
                dest = shipment.get("destination", "")
                if dest:
                    check["status"] = "REQUIRES_CHECK"
                    check["details"] = f"Destination: {dest}"
                else:
                    check["status"] = "FAIL"
                    check["details"] = "No destination country"
                    if check["blocking"]:
                        results["blocking_issues"].append("Embargo check: no destination")

            else:
                check["status"] = "REQUIRES_CHECK"
                check["details"] = f"Data sources: {layer['data_sources']}"

            compliance[layer_name] = check
        results["compliance"] = compliance

    def _check_workflow(self, shipment, results):
        for step in self.workflow:
            step_name = step["touchpoint"]
            completed = step_name in shipment.get("completed_steps", [])
            results["workflow_status"][step_name] = {
                "step": step["step"],
                "auto": step["auto"],
                "blocking_risk": step["blocking_risk"],
                "completed": completed,
                "manual_touch": step["manual_touch"],
            }

    def _determine_overall_status(self, results):
        if results["blocking_issues"]:
            results["overall_status"] = "BLOCKED"
        elif any(
            c["status"] in ("REQUIRES_SCREENING", "REQUIRES_VERIFICATION", "REQUIRES_CHECK", "REQUIRES_CLASSIFICATION")
            for c in results["compliance"].values()
        ):
            results["overall_status"] = "PENDING_REVIEW"
        elif any(d["status"] == "MISSING" for d in results["documents"].values()):
            results["overall_status"] = "INCOMPLETE"
        else:
            results["overall_status"] = "READY"

    def get_checklist_by_phase(self, phase: str) -> list:
        return [item for item in self.checklist if item["phase"] == phase]

    def get_critical_items(self) -> list:
        return [item for item in self.checklist if item["priority"] == "Critical"]

    def get_blocking_workflow_steps(self) -> list:
        return [step for step in self.workflow if step["blocking_risk"] in ("High", "Critical")]

    def get_required_systems(self, priority: str = None) -> list:
        if priority:
            return [s for s in self.systems if s["priority"] == priority]
        return self.systems
