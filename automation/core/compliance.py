import json
from pathlib import Path
from datetime import datetime, timezone

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class ComplianceScreener:
    EMBARGOED_COUNTRIES = {
        "CU", "IR", "KP", "SY", "RU", "BY",
    }

    SANCTIONED_ENTITIES_SAMPLE = [
        "EXAMPLE SANCTIONED ENTITY",
    ]

    def __init__(self):
        with open(CONFIG_DIR / "screening.json") as f:
            self.layers = json.load(f)

    def screen_shipment(self, shipment: dict) -> dict:
        report = {
            "shipment_ref": shipment.get("reference", "UNKNOWN"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "layers": {},
            "blocked": False,
            "blocking_layers": [],
            "requires_escalation": [],
        }

        for layer in self.layers:
            result = self._run_layer(layer, shipment)
            report["layers"][layer["layer"]] = result

            if result["blocked"]:
                report["blocked"] = True
                report["blocking_layers"].append(layer["layer"])

            if result["escalate"]:
                report["requires_escalation"].append({
                    "layer": layer["layer"],
                    "escalation_to": layer["escalation"],
                    "reason": result["reason"],
                })

        return report

    def _run_layer(self, layer: dict, shipment: dict) -> dict:
        layer_name = layer["layer"]
        is_blocking = layer["blocking"] == "Yes"

        dispatch = {
            "Sanctions & Denied Parties": self._screen_sanctions,
            "Export Control Classification": self._screen_export_control,
            "End-Use / End-User Verification": self._screen_end_use,
            "Anti-Bribery & AML": self._screen_aml,
            "EUDR Deforestation": self._screen_eudr,
            "EU CBAM": self._screen_cbam,
            "US UFLPA Forced Labor": self._screen_uflpa,
            "Country Embargo Check": self._screen_embargo,
        }

        handler = dispatch.get(layer_name, self._screen_default)
        return handler(shipment, is_blocking)

    def _screen_sanctions(self, shipment, is_blocking):
        parties = shipment.get("parties", {})
        hits = []
        for role, name in parties.items():
            if name.upper() in (e.upper() for e in self.SANCTIONED_ENTITIES_SAMPLE):
                hits.append({"party": name, "role": role, "list": "SAMPLE"})

        if hits:
            return {
                "status": "HIT", "blocked": is_blocking, "escalate": True,
                "reason": f"Sanctions hit on {len(hits)} party/parties",
                "details": hits,
            }
        if not parties:
            return {
                "status": "INCOMPLETE", "blocked": is_blocking, "escalate": True,
                "reason": "No party data provided", "details": [],
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": "All parties cleared", "details": [],
        }

    def _screen_export_control(self, shipment, is_blocking):
        eccn = shipment.get("eccn", "")
        if not eccn:
            return {
                "status": "UNCLASSIFIED", "blocked": is_blocking, "escalate": True,
                "reason": "Product not classified under EAR/ITAR/EU", "details": [],
            }
        controlled = eccn != "EAR99" and not eccn.startswith("NLR")
        if controlled:
            return {
                "status": "CONTROLLED", "blocked": is_blocking, "escalate": True,
                "reason": f"ECCN {eccn} is a controlled classification",
                "details": {"eccn": eccn},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": f"ECCN {eccn} — not controlled", "details": {"eccn": eccn},
        }

    def _screen_end_use(self, shipment, is_blocking):
        end_user = shipment.get("parties", {}).get("consignee", "")
        end_use = shipment.get("end_use", "")
        if not end_user:
            return {
                "status": "INCOMPLETE", "blocked": is_blocking, "escalate": True,
                "reason": "No end-user identified", "details": [],
            }
        military_keywords = ["military", "defense", "defence", "army", "navy", "air force", "nuclear"]
        flagged = any(kw in end_use.lower() for kw in military_keywords) if end_use else False
        if flagged:
            return {
                "status": "FLAGGED", "blocked": is_blocking, "escalate": True,
                "reason": f"End-use contains sensitive keywords: {end_use}", "details": {},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": "End-use verification passed", "details": {},
        }

    def _screen_aml(self, shipment, is_blocking):
        parties = shipment.get("parties", {})
        if not parties:
            return {
                "status": "INCOMPLETE", "blocked": False, "escalate": True,
                "reason": "No party data for AML screening", "details": [],
            }
        return {
            "status": "REQUIRES_EXTERNAL", "blocked": False, "escalate": False,
            "reason": "AML screening requires external watchlist check",
            "details": {"parties_to_screen": list(parties.keys())},
        }

    def _screen_eudr(self, shipment, is_blocking):
        dest = shipment.get("destination", "").upper()
        eu_countries = {
            "DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "FI", "IE",
            "GR", "SK", "SI", "LT", "LV", "EE", "CY", "MT", "LU", "HR",
            "BG", "RO", "CZ", "DK", "SE", "PL", "HU",
        }
        if dest not in eu_countries:
            return {
                "status": "NOT_APPLICABLE", "blocked": False, "escalate": False,
                "reason": f"Destination {dest} not in EU", "details": {},
            }
        has_geolocation = shipment.get("eudr_geolocation_data", False)
        if not has_geolocation:
            return {
                "status": "MISSING_DATA", "blocked": is_blocking, "escalate": True,
                "reason": "EUDR geolocation data not provided", "details": {},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": "EUDR due diligence data present", "details": {},
        }

    def _screen_cbam(self, shipment, is_blocking):
        dest = shipment.get("destination", "").upper()
        eu_countries = {
            "DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "FI", "IE",
            "GR", "SK", "SI", "LT", "LV", "EE", "CY", "MT", "LU", "HR",
            "BG", "RO", "CZ", "DK", "SE", "PL", "HU",
        }
        cbam_products = ["iron", "steel", "aluminium", "cement", "fertilizer", "electricity", "hydrogen"]
        if dest not in eu_countries:
            return {
                "status": "NOT_APPLICABLE", "blocked": False, "escalate": False,
                "reason": "Non-EU destination", "details": {},
            }
        product = shipment.get("product", "").lower()
        is_cbam = any(kw in product for kw in cbam_products)
        if not is_cbam:
            return {
                "status": "NOT_APPLICABLE", "blocked": False, "escalate": False,
                "reason": "Product not subject to CBAM", "details": {},
            }
        has_emissions = shipment.get("cbam_emissions_data", False)
        if not has_emissions:
            return {
                "status": "MISSING_DATA", "blocked": is_blocking, "escalate": True,
                "reason": "CBAM emissions data not provided", "details": {},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": "CBAM declaration data present", "details": {},
        }

    def _screen_uflpa(self, shipment, is_blocking):
        dest = shipment.get("destination", "").upper()
        if dest != "US":
            return {
                "status": "NOT_APPLICABLE", "blocked": False, "escalate": False,
                "reason": "Non-US destination", "details": {},
            }
        supply_chain_mapped = shipment.get("supply_chain_mapped", False)
        if not supply_chain_mapped:
            return {
                "status": "INCOMPLETE", "blocked": is_blocking, "escalate": True,
                "reason": "Supply chain not mapped for UFLPA compliance", "details": {},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": "Supply chain mapping verified", "details": {},
        }

    def _screen_embargo(self, shipment, is_blocking):
        dest = shipment.get("destination", "").upper()
        if not dest:
            return {
                "status": "INCOMPLETE", "blocked": is_blocking, "escalate": True,
                "reason": "No destination country specified", "details": [],
            }
        if dest in self.EMBARGOED_COUNTRIES:
            return {
                "status": "EMBARGOED", "blocked": True, "escalate": True,
                "reason": f"Destination {dest} is under embargo",
                "details": {"country": dest},
            }
        return {
            "status": "CLEAR", "blocked": False, "escalate": False,
            "reason": f"Destination {dest} not embargoed",
            "details": {"country": dest},
        }

    def _screen_default(self, shipment, is_blocking):
        return {
            "status": "REQUIRES_MANUAL", "blocked": False, "escalate": False,
            "reason": "Manual screening required", "details": {},
        }
