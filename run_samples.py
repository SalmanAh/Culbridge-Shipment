"""
Sample Input and Output Cases
Culbridge Export Compliance Validation Engine

Run this file to see the validation engine in action.
"""

import json
from validator import validate_shipment


# ──────────────────────────────────────────────
# SAMPLE INPUT CASES
# ──────────────────────────────────────────────

# Case 1: Clean shipment - should PASS all rules
shipment_pass = {
    "shipment_id": "CLB-2026-001",
    "product_type": "sesame seeds",
    "hs_code": "1207 40 90",
    "origin_country": "Nigeria",
    "destination_port": "rotterdam",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2026-12-31"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "SGS Nigeria Limited"
        },
        "certificate_of_origin": {
            "present": True
        }
    }
}

# Case 2: Multiple issues - should FLAG
shipment_fail = {
    "shipment_id": "CLB-2026-002",
    "product_type": "sesame seeds",
    "hs_code": "1804 00 00",  # Wrong: this is cocoa butter's HS code
    "origin_country": "Nigeria",
    "destination_port": "rotterdam",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2025-01-15"  # Expired
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "detected",  # Detected = instant rejection
            "issuing_lab": "Lagos General Testing Lab"  # Not ISO/IEC 17025 accredited
        },
        "certificate_of_origin": {
            "present": True
        }
    }
}

# Case 3: Hamburg shipment with cocoa - sustainability cert missing - should FLAG
shipment_hamburg_fail = {
    "shipment_id": "CLB-2026-003",
    "product_type": "cocoa butter",
    "hs_code": "1804 00 00",
    "origin_country": "Nigeria",
    "destination_port": "hamburg",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2026-10-01"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "Bureau Veritas Nigeria"
        },
        "certificate_of_origin": {
            "present": True
        }
        # sustainability_certificate intentionally missing
    }
}


# ──────────────────────────────────────────────
# RUN AND PRINT RESULTS
# ──────────────────────────────────────────────

def print_result(result: dict):
    print("=" * 60)
    print(f"Shipment ID  : {result['shipment_id']}")
    print(f"Product      : {result['product']}")
    print(f"Destination  : {result['destination']}")
    print(f"Status       : {result['overall_status']}")
    print(f"Rules Checked: {result['total_rules_checked']}")
    print(f"Flags        : {result['total_flags']}")
    print(f"Summary      : {result['summary']}")
    print()
    print("Rule Breakdown:")
    for r in result["rule_results"]:
        status_icon = "✓" if r["status"] == "PASS" else "✗"
        print(f"  [{status_icon}] {r['rule']}: {r['status']}")
        print(f"       {r['reason']}")
    print("=" * 60)
    print()


if __name__ == "__main__":
    print("\nCULBRIDGE EXPORT COMPLIANCE VALIDATION ENGINE")
    print("Running sample validation cases...\n")

    print("CASE 1: Expected PASS")
    print_result(validate_shipment(shipment_pass))

    print("CASE 2: Expected FLAG (multiple issues)")
    print_result(validate_shipment(shipment_fail))

    print("CASE 3: Expected FLAG (Hamburg sustainability cert missing)")
    print_result(validate_shipment(shipment_hamburg_fail))

    # Also export results as JSON for review
    all_results = {
        "case_1_expected_pass": validate_shipment(shipment_pass),
        "case_2_expected_flag": validate_shipment(shipment_fail),
        "case_3_hamburg_flag": validate_shipment(shipment_hamburg_fail),
    }

    with open("sample_output.json", "w") as f:
        json.dump(all_results, f, indent=2)

    print("Full JSON output saved to sample_output.json")
