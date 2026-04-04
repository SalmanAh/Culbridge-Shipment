"""
Sample Input and Output Cases
Culbridge Export Compliance Validation Engine v2.0

Run this file to see the validation engine in action with all 7 rules.
"""

import json
from validator import validate_shipment


# ──────────────────────────────────────────────
# SAMPLE INPUT CASES
# ──────────────────────────────────────────────

# Case 1: Clean shipment to Netherlands - should PASS all rules
shipment_pass_netherlands = {
    "shipment_id": "CLB-2026-001",
    "product_type": "sesame seeds",
    "hs_code": "1207 40 90 00",
    "origin_country": "Nigeria",
    "destination_country": "netherlands",
    "destination_port": "Rotterdam",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2026-12-31"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "SGS Nigeria Limited",
            "pesticide_residues": {
                "glyphosate": 0.03,
                "chlorpyrifos": 0.005,
                "cypermethrin": 0.2
            }
        },
        "certificate_of_origin": {
            "present": True
        }
    }
}

# Case 2: Multiple issues - wrong HS code, expired cert, Salmonella detected, unaccredited lab
shipment_multiple_flags = {
    "shipment_id": "CLB-2026-002",
    "product_type": "sesame seeds",
    "hs_code": "1804.00.00.00",  # Wrong: this is cocoa butter's HS code
    "origin_country": "Nigeria",
    "destination_country": "netherlands",
    "destination_port": "Rotterdam",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2025-01-15"  # Expired
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "detected",  # Detected = instant rejection
            "issuing_lab": "Lagos General Testing Lab",  # Not accredited
            "pesticide_residues": {
                "glyphosate": 0.02
            }
        },
        "certificate_of_origin": {
            "present": True
        }
    }
}

# Case 3: Cocoa butter to Germany - sustainability cert missing
shipment_germany_sustainability_missing = {
    "shipment_id": "CLB-2026-003",
    "product_type": "cocoa butter",
    "hs_code": "1804000000",
    "origin_country": "Nigeria",
    "destination_country": "germany",
    "destination_port": "Hamburg",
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
        # eudr_certificate also missing
    }
}

# Case 4: Cocoa beans to Germany - EUDR certificate missing
shipment_eudr_missing = {
    "shipment_id": "CLB-2026-004",
    "product_type": "cocoa beans",
    "hs_code": "1801 00 00 00",
    "origin_country": "Nigeria",
    "destination_country": "germany",
    "destination_port": "Hamburg",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2027-03-15"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "Intertek Nigeria"
        },
        "certificate_of_origin": {
            "present": True
        },
        "sustainability_certificate": {
            "present": True
        }
        # eudr_certificate missing
    }
}

# Case 5: Sesame seeds with MRL violations
shipment_mrl_violation = {
    "shipment_id": "CLB-2026-005",
    "product_type": "sesame seeds",
    "hs_code": "1207409000",
    "origin_country": "Nigeria",
    "destination_country": "belgium",
    "destination_port": "Antwerp",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2026-08-20"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "ALS Global Nigeria",
            "pesticide_residues": {
                "glyphosate": 0.08,  # Exceeds limit of 0.05 for sesame seeds
                "chlorpyrifos": 0.02,  # Exceeds limit of 0.01
                "cypermethrin": 0.3  # Within limit
            }
        },
        "certificate_of_origin": {
            "present": True
        }
    }
}

# Case 6: Palm oil to France - EUDR required, all compliant
shipment_palm_oil_pass = {
    "shipment_id": "CLB-2026-006",
    "product_type": "palm oil",
    "hs_code": "1511100000",
    "origin_country": "Nigeria",
    "destination_country": "france",
    "destination_port": "Le Havre",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2026-11-30"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "TÜV Rheinland Nigeria"
        },
        "certificate_of_origin": {
            "present": True
        },
        "eudr_certificate": {
            "present": True
        }
    }
}

# Case 7: Groundnuts to Germany - all requirements met
shipment_groundnuts_germany_pass = {
    "shipment_id": "CLB-2026-007",
    "product_type": "groundnuts",
    "hs_code": "1202 42 00 00",
    "origin_country": "Nigeria",
    "destination_country": "germany",
    "destination_port": "Bremerhaven",
    "documents": {
        "phytosanitary_certificate": {
            "present": True,
            "expiry_date": "2027-01-10"
        },
        "lab_report": {
            "present": True,
            "salmonella_result": "absent",
            "issuing_lab": "SGS Nigeria Limited",
            "pesticide_residues": {
                "glyphosate": 0.05,
                "chlorpyrifos": 0.008
            }
        },
        "certificate_of_origin": {
            "present": True
        },
        "sustainability_certificate": {
            "present": True
        }
    }
}


# ──────────────────────────────────────────────
# RUN AND PRINT RESULTS
# ──────────────────────────────────────────────

def print_result(result: dict):
    """Print result in a compact format for batch testing."""
    print("=" * 80)
    print(f"Shipment ID  : {result['shipment_id']}")
    print(f"Product      : {result['product']}")
    print(f"Destination  : {result['destination_country'].upper()} ({result['destination_port']})")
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
        print(f"       Regulation: {r['regulation_id']}, {r['legal_reference']}")
    print("=" * 80)
    print()


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("CULBRIDGE EXPORT COMPLIANCE VALIDATION ENGINE v2.0")
    print("Running comprehensive validation test cases...")
    print("=" * 80 + "\n")

    test_cases = [
        ("CASE 1: Clean shipment to Netherlands - Expected PASS", shipment_pass_netherlands),
        ("CASE 2: Multiple issues - Expected FLAG (4+ issues)", shipment_multiple_flags),
        ("CASE 3: Germany sustainability missing - Expected FLAG", shipment_germany_sustainability_missing),
        ("CASE 4: EUDR certificate missing - Expected FLAG", shipment_eudr_missing),
        ("CASE 5: MRL violations - Expected FLAG", shipment_mrl_violation),
        ("CASE 6: Palm oil with EUDR - Expected PASS", shipment_palm_oil_pass),
        ("CASE 7: Groundnuts to Germany all compliant - Expected PASS", shipment_groundnuts_germany_pass),
    ]

    all_results = {}
    
    for case_name, shipment in test_cases:
        print(case_name)
        result = validate_shipment(shipment)
        print_result(result)
        all_results[shipment['shipment_id']] = result

    # Export all results as JSON for review
    with open("sample_output.json", "w", encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 80)
    print("Full JSON output saved to sample_output.json")
    print("=" * 80 + "\n")
