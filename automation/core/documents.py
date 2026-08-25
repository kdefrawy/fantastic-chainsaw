import json
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class DocumentValidator:
    def __init__(self):
        with open(CONFIG_DIR / "documents.json") as f:
            self.document_matrix = json.load(f)
        self._matrix_by_name = {d["document"]: d for d in self.document_matrix}

    def validate_document_pack(self, shipment: dict) -> dict:
        required = self._determine_required(shipment)
        provided = set(shipment.get("documents_provided", []))

        report = {
            "required_count": len(required),
            "provided_count": len(provided & required),
            "missing_count": len(required - provided),
            "extra_count": len(provided - required),
            "complete": required <= provided,
            "documents": {},
        }

        for doc_name in sorted(required | provided):
            matrix_entry = self._matrix_by_name.get(doc_name, {})
            is_required = doc_name in required
            is_provided = doc_name in provided

            doc_report = {
                "required": is_required,
                "provided": is_provided,
                "auto_pct": matrix_entry.get("auto_pct", 0),
                "validation_rules": matrix_entry.get("validation_rules", ""),
                "signature_required": matrix_entry.get("signature_req") == "Yes",
                "retention_years": matrix_entry.get("retention_yrs", 0),
                "validations": [],
            }

            if is_required and not is_provided:
                doc_report["status"] = "MISSING"
            elif is_provided and is_required:
                doc_report["status"] = "OK"
                doc_report["validations"] = self._validate_single(
                    doc_name, shipment.get("document_data", {}).get(doc_name, {})
                )
            elif is_provided and not is_required:
                doc_report["status"] = "EXTRA"
            else:
                doc_report["status"] = "NOT_REQUIRED"

            report["documents"][doc_name] = doc_report

        return report

    def _determine_required(self, shipment):
        required = {"Commercial Invoice", "Packing List", "Export Customs Declaration"}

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
        dest = shipment.get("destination", "").upper()
        if dest in eu_countries and shipment.get("preferential_origin"):
            required.add("EUR.1 / Form A")

        return required

    def _validate_single(self, doc_name, doc_data):
        validations = []
        rules = self._matrix_by_name.get(doc_name, {}).get("validation_rules", "")

        if doc_name == "Commercial Invoice":
            validations.extend(self._validate_commercial_invoice(doc_data))
        elif doc_name == "Packing List":
            validations.extend(self._validate_packing_list(doc_data))
        elif doc_name == "Bill of Lading / AWB":
            validations.extend(self._validate_bol(doc_data))
        elif doc_name == "Certificate of Origin":
            validations.extend(self._validate_coo(doc_data))
        elif doc_name == "Dangerous Goods Declaration":
            validations.extend(self._validate_dgd(doc_data))

        return validations

    def _validate_commercial_invoice(self, data):
        checks = []
        checks.append({
            "rule": "Value matches order",
            "status": "PASS" if data.get("value_matches") else "FAIL",
        })
        checks.append({
            "rule": "Currency correct",
            "status": "PASS" if data.get("currency") else "FAIL",
        })
        checks.append({
            "rule": "Incoterms stated",
            "status": "PASS" if data.get("incoterm") else "FAIL",
        })
        return checks

    def _validate_packing_list(self, data):
        checks = []
        checks.append({
            "rule": "Weight/dims match carrier limits",
            "status": "PASS" if data.get("weight_validated") else "FAIL",
        })
        checks.append({
            "rule": "Total qty correct",
            "status": "PASS" if data.get("qty_validated") else "FAIL",
        })
        return checks

    def _validate_bol(self, data):
        checks = []
        checks.append({
            "rule": "Consignee data present",
            "status": "PASS" if data.get("consignee") else "FAIL",
        })
        checks.append({
            "rule": "Cargo description present",
            "status": "PASS" if data.get("cargo_description") else "FAIL",
        })
        checks.append({
            "rule": "Voyage/flight data present",
            "status": "PASS" if data.get("voyage") else "FAIL",
        })
        return checks

    def _validate_coo(self, data):
        checks = []
        checks.append({
            "rule": "Origin criteria met",
            "status": "PASS" if data.get("origin_criteria") else "FAIL",
        })
        checks.append({
            "rule": "Preferential vs non-preferential determined",
            "status": "PASS" if data.get("preference_type") else "FAIL",
        })
        return checks

    def _validate_dgd(self, data):
        checks = []
        checks.append({
            "rule": "UN number present",
            "status": "PASS" if data.get("un_number") else "FAIL",
        })
        checks.append({
            "rule": "Hazard class assigned",
            "status": "PASS" if data.get("hazard_class") else "FAIL",
        })
        checks.append({
            "rule": "Packing group assigned",
            "status": "PASS" if data.get("packing_group") else "FAIL",
        })
        checks.append({
            "rule": "IMDG code present",
            "status": "PASS" if data.get("imdg_code") else "FAIL",
        })
        return checks

    def get_automation_summary(self) -> dict:
        total = len(self.document_matrix)
        fully_auto = sum(1 for d in self.document_matrix if d["auto_pct"] >= 1.0)
        avg_auto = sum(d["auto_pct"] for d in self.document_matrix) / total if total else 0
        sig_required = sum(1 for d in self.document_matrix if d["signature_req"] == "Yes")

        return {
            "total_document_types": total,
            "fully_automated": fully_auto,
            "average_automation": round(avg_auto * 100, 1),
            "signature_required": sig_required,
            "documents": [
                {"name": d["document"], "auto_pct": d["auto_pct"], "signature": d["signature_req"]}
                for d in self.document_matrix
            ],
        }
