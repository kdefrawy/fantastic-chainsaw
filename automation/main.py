#!/usr/bin/env python3
"""DEXPRO Export Automation System — CLI entry point."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from automation.generators.verification import generate_verification_sheet
from automation.generators.reports import generate_compliance_report, generate_readiness_report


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


def cmd_verify(args):
    shipment = load_shipment(args.input) if args.input else SAMPLE_SHIPMENT
    output = generate_verification_sheet(shipment, args.output)
    if not args.output:
        print(output)


def cmd_compliance(args):
    shipment = load_shipment(args.input) if args.input else SAMPLE_SHIPMENT
    output = generate_compliance_report(shipment, args.output)
    if not args.output:
        print(output)


def cmd_readiness(args):
    shipment = load_shipment(args.input) if args.input else SAMPLE_SHIPMENT
    output = generate_readiness_report(shipment, args.output)
    if not args.output:
        print(output)


def cmd_all(args):
    shipment = load_shipment(args.input) if args.input else SAMPLE_SHIPMENT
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


def cmd_sample(args):
    print(json.dumps(SAMPLE_SHIPMENT, indent=2))


def main():
    parser = argparse.ArgumentParser(
        prog="dexpro",
        description="DEXPRO Export Automation System",
    )
    sub = parser.add_subparsers(dest="command")

    p_verify = sub.add_parser("verify", help="Generate verification sheet")
    p_verify.add_argument("-i", "--input", help="Shipment JSON file")
    p_verify.add_argument("-o", "--output", help="Output file path")

    p_compliance = sub.add_parser("compliance", help="Generate compliance report")
    p_compliance.add_argument("-i", "--input", help="Shipment JSON file")
    p_compliance.add_argument("-o", "--output", help="Output file path")

    p_readiness = sub.add_parser("readiness", help="Generate readiness report")
    p_readiness.add_argument("-i", "--input", help="Shipment JSON file")
    p_readiness.add_argument("-o", "--output", help="Output file path")

    p_all = sub.add_parser("all", help="Generate all reports")
    p_all.add_argument("-i", "--input", help="Shipment JSON file")
    p_all.add_argument("-d", "--output-dir", help="Output directory")

    sub.add_parser("sample", help="Print sample shipment JSON")

    args = parser.parse_args()

    commands = {
        "verify": cmd_verify,
        "compliance": cmd_compliance,
        "readiness": cmd_readiness,
        "all": cmd_all,
        "sample": cmd_sample,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
