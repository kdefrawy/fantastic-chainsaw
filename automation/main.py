#!/usr/bin/env python3
"""DEXPRO Export Automation System — CLI entry point."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automation.generators.verification import generate_verification_sheet
from automation.generators.reports import generate_compliance_report, generate_readiness_report
from automation.generators.dashboard import generate_implementation_dashboard

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

SAMPLE_SHIPMENT = {
    "reference": "DXP-2026-0001",
    "product": "Zircon Sand",
    "hs_code": "2615.10",
    "eccn": "EAR99",
    "destination": "DE",
    "incoterm": "CIF",
    "value": 185000.00,
    "currency": "USD",
    "weight_kg": 25000,
    "parties": {
        "exporter": "DEXPRO International Trading",
        "manufacturer": "Egyptian Black Sands Company (EBSC)",
        "consignee": "Bremen Minerals GmbH",
        "notify_party": "Deutsche Rohstoffe Logistics AG",
        "freight_forwarder": "Maersk Logistics",
    },
    "end_use": "Industrial ceramics production",
    "certificate_of_origin_required": True,
    "preferential_origin": True,
    "lc_required": True,
    "dangerous_goods": False,
    "export_license_required": False,
    "documents_provided": [
        "Commercial Invoice",
        "Packing List",
        "Certificate of Origin",
        "Bill of Lading / AWB",
        "Shipper's Letter of Instruction",
        "EUR.1 / Form A",
    ],
    "document_data": {
        "Commercial Invoice": {
            "value_matches": True,
            "currency": "USD",
            "incoterm": "CIF",
        },
        "Packing List": {
            "weight_validated": True,
            "qty_validated": True,
        },
        "Bill of Lading / AWB": {
            "consignee": "Bremen Minerals GmbH",
            "cargo_description": "Zircon Sand in bulk bags",
            "voyage": "MAERSK SELETAR 2026W12",
        },
        "Certificate of Origin": {
            "origin_criteria": True,
            "preference_type": "EUR.1",
        },
    },
    "completed_steps": [
        "Order Ingestion",
        "Credit & Payment Terms",
        "Product Classification",
        "License Determination",
    ],
    "eudr_geolocation_data": True,
    "supply_chain_mapped": False,
}


def load_shipment(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def load_template(name: str) -> dict:
    path = TEMPLATES_DIR / f"{name}.json"
    if not path.exists():
        available = [f.stem for f in TEMPLATES_DIR.glob("*.json")]
        print(f"Template '{name}' not found. Available: {', '.join(available)}")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


def resolve_shipment(args):
    if getattr(args, "input", None):
        shipment = load_shipment(args.input)
        if getattr(args, "template", None):
            template = load_template(args.template)
            template.update(shipment)
            return template
        return shipment
    if getattr(args, "template", None):
        return load_template(args.template)
    return SAMPLE_SHIPMENT


def cmd_verify(args):
    shipment = resolve_shipment(args)
    output = generate_verification_sheet(shipment, args.output)
    if not args.output:
        print(output)


def cmd_compliance(args):
    shipment = resolve_shipment(args)
    output = generate_compliance_report(shipment, args.output)
    if not args.output:
        print(output)


def cmd_readiness(args):
    shipment = resolve_shipment(args)
    output = generate_readiness_report(shipment, args.output)
    if not args.output:
        print(output)


def cmd_dashboard(args):
    output = generate_implementation_dashboard(args.output)
    if not args.output:
        print(output)


def cmd_all(args):
    shipment = resolve_shipment(args)
    out_dir = Path(args.output_dir) if args.output_dir else None
    ref = shipment.get("reference", "shipment")

    reports = [
        ("verification", generate_verification_sheet),
        ("compliance", generate_compliance_report),
        ("readiness", generate_readiness_report),
    ]

    for name, generator in reports:
        out_path = None
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = str(out_dir / f"{ref}_{name}.txt")

        output = generator(shipment, out_path)

        if out_path:
            print(f"  [{name.upper()}] -> {out_path}")
        else:
            print(output)
            print("\n")

    dash_path = None
    if out_dir:
        dash_path = str(out_dir / "implementation_dashboard.txt")
    output = generate_implementation_dashboard(dash_path)
    if dash_path:
        print(f"  [DASHBOARD] -> {dash_path}")
    else:
        print(output)


def cmd_batch(args):
    input_dir = Path(args.input_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(input_dir.glob("*.json"))
    if not files:
        print(f"No JSON files found in {input_dir}")
        sys.exit(1)

    print(f"DEXPRO Batch Processing — {len(files)} shipment(s)")
    print("=" * 60)

    for shipment_file in files:
        shipment = load_shipment(str(shipment_file))
        ref = shipment.get("reference", shipment_file.stem)
        print(f"\n  Processing: {ref}")

        reports = [
            ("verification", generate_verification_sheet),
            ("compliance", generate_compliance_report),
            ("readiness", generate_readiness_report),
        ]

        for name, generator in reports:
            out_path = str(out_dir / f"{ref}_{name}.txt")
            generator(shipment, out_path)
            print(f"    [{name.upper()}] -> {out_path}")

    print(f"\n{'=' * 60}")
    print(f"Batch complete. {len(files)} shipment(s) processed -> {out_dir}")


def cmd_templates(args):
    templates = sorted(TEMPLATES_DIR.glob("*.json"))
    if not templates:
        print("No templates found.")
        return
    print("Available DEXPRO product templates:")
    print("-" * 50)
    for t in templates:
        data = json.loads(t.read_text())
        print(f"  {t.stem:20s}  {data.get('product', '')}  (HS {data.get('hs_code', '')})")


def cmd_sample(args):
    print(json.dumps(SAMPLE_SHIPMENT, indent=2))


def _add_common_args(parser):
    parser.add_argument("-i", "--input", help="Shipment JSON file")
    parser.add_argument("-t", "--template", help="Product template name (e.g. zircon, ilmenite)")
    parser.add_argument("-o", "--output", help="Output file path")


def main():
    parser = argparse.ArgumentParser(
        prog="dexpro",
        description="DEXPRO Export Automation System",
    )
    sub = parser.add_subparsers(dest="command")

    p_verify = sub.add_parser("verify", help="Generate verification sheet")
    _add_common_args(p_verify)

    p_compliance = sub.add_parser("compliance", help="Generate compliance report")
    _add_common_args(p_compliance)

    p_readiness = sub.add_parser("readiness", help="Generate readiness report")
    _add_common_args(p_readiness)

    p_all = sub.add_parser("all", help="Generate all reports")
    p_all.add_argument("-i", "--input", help="Shipment JSON file")
    p_all.add_argument("-t", "--template", help="Product template name")
    p_all.add_argument("-d", "--output-dir", help="Output directory")

    p_batch = sub.add_parser("batch", help="Batch process multiple shipments")
    p_batch.add_argument("input_dir", help="Directory containing shipment JSON files")
    p_batch.add_argument("-d", "--output-dir", default="output", help="Output directory (default: output)")

    p_dashboard = sub.add_parser("dashboard", help="Generate implementation dashboard")
    p_dashboard.add_argument("-o", "--output", help="Output file path")

    sub.add_parser("templates", help="List available product templates")
    sub.add_parser("sample", help="Print sample shipment JSON")

    args = parser.parse_args()

    commands = {
        "verify": cmd_verify,
        "compliance": cmd_compliance,
        "readiness": cmd_readiness,
        "all": cmd_all,
        "dashboard": cmd_dashboard,
        "batch": cmd_batch,
        "templates": cmd_templates,
        "sample": cmd_sample,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
