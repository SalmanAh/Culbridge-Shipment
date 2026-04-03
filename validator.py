"""
Culbridge Export Compliance Validation Engine
Deterministic rule-based validation for EU-bound shipments.
Each rule returns a clear PASS or FLAG with a traceable reason.
"""

# ──────────────────────────────────────────────
# RULE DEFINITIONS
# ──────────────────────────────────────────────

# Valid HS code mappings for supported product types
HS_CODE_MAP = {
    "sesame seeds":  ["1207409000", "120740900", "1207 40 90"],
    "cocoa butter":  ["1804000000", "180400000", "1804 00 00"],
    "cocoa beans":   ["1801000000", "180100000", "1801 00 00"],
    "groundnuts":    ["1202420000", "120242000", "1202 42 00"],
}

# Accredited labs recognised under ISO/IEC 17025
ACCREDITED_LABS = [
    "NAFDAC Accredited Lab Lagos",
    "SGS Nigeria Limited",
    "Intertek Nigeria",
    "Bureau Veritas Nigeria",
    "TÜV Rheinland Nigeria",
    "ALS Global Nigeria",
]

# Ports and their required corridor rules
PORT_RULES = {
    "rotterdam": {
        "requires_sustainability_proof": False,
        "requires_traceability_proof": False,
    },
    "hamburg": {
        "requires_sustainability_proof": True,
        "requires_traceability_proof": True,
    },
    "bremerhaven": {
        "requires_sustainability_proof": True,
        "requires_traceability_proof": True,
    },
}

# Products that trigger sustainability/traceability checks at Hamburg/Bremerhaven
SUSTAINABILITY_SENSITIVE_PRODUCTS = ["cocoa butter", "cocoa beans", "groundnuts"]


# ──────────────────────────────────────────────
# INDIVIDUAL VALIDATION RULES
# ──────────────────────────────────────────────

def rule_hs_code_match(shipment: dict) -> dict:
    """
    Rule 1: HS code must match the declared product type.
    Regulation: EU Combined Nomenclature + Regulation (EU) 2019/1793.
    """
    product = shipment.get("product_type", "").strip().lower()
    hs_code = shipment.get("hs_code", "").strip().replace(" ", "")

    if product not in HS_CODE_MAP:
        return {
            "rule": "HS Code Match",
            "status": "FLAG",
            "reason": f"Product type '{product}' is not in the supported product list. Cannot validate HS code."
        }

    valid_codes = [code.replace(" ", "") for code in HS_CODE_MAP[product]]
    if hs_code in valid_codes:
        return {
            "rule": "HS Code Match",
            "status": "PASS",
            "reason": f"HS code {shipment['hs_code']} correctly matches product type '{product}'."
        }
    else:
        return {
            "rule": "HS Code Match",
            "status": "FLAG",
            "reason": (
                f"HS code {shipment['hs_code']} does not match product type '{product}'. "
                f"Expected one of: {HS_CODE_MAP[product]}."
            )
        }


def rule_phytosanitary_certificate(shipment: dict) -> dict:
    """
    Rule 2: A valid Phytosanitary certificate must be present and not expired.
    Regulation: Regulation (EU) 2017/625 on official controls.
    """
    from datetime import date

    docs = shipment.get("documents", {})
    cert = docs.get("phytosanitary_certificate", {})

    if not cert.get("present", False):
        return {
            "rule": "Phytosanitary Certificate",
            "status": "FLAG",
            "reason": "Phytosanitary certificate is missing. Required under Regulation (EU) 2017/625."
        }

    expiry_str = cert.get("expiry_date", "")
    if not expiry_str:
        return {
            "rule": "Phytosanitary Certificate",
            "status": "FLAG",
            "reason": "Phytosanitary certificate has no expiry date declared. Cannot confirm validity."
        }

    try:
        expiry_date = date.fromisoformat(expiry_str)
    except ValueError:
        return {
            "rule": "Phytosanitary Certificate",
            "status": "FLAG",
            "reason": f"Phytosanitary certificate expiry date format is invalid: '{expiry_str}'. Use YYYY-MM-DD."
        }

    if expiry_date < date.today():
        return {
            "rule": "Phytosanitary Certificate",
            "status": "FLAG",
            "reason": f"Phytosanitary certificate expired on {expiry_str}. An up-to-date certificate is required."
        }

    return {
        "rule": "Phytosanitary Certificate",
        "status": "PASS",
        "reason": f"Phytosanitary certificate is present and valid until {expiry_str}."
    }


def rule_salmonella_absent(shipment: dict) -> dict:
    """
    Rule 3: Salmonella must be completely absent in 25g sample.
    Regulation: EU Regulation 2019/1793 (Annex II), zero-tolerance policy.
    Nigerian sesame seeds are subject to 50% physical checks for Salmonella.
    """
    docs = shipment.get("documents", {})
    lab_report = docs.get("lab_report", {})

    if not lab_report.get("present", False):
        return {
            "rule": "Salmonella Absence",
            "status": "FLAG",
            "reason": "Lab report is missing. A Salmonella test report is mandatory for Nigerian sesame seeds under Regulation (EU) 2019/1793."
        }

    salmonella_result = lab_report.get("salmonella_result", "").strip().lower()

    if salmonella_result == "absent":
        return {
            "rule": "Salmonella Absence",
            "status": "PASS",
            "reason": "Lab report confirms Salmonella absent in 25g sample. Meets EU zero-tolerance requirement."
        }
    elif salmonella_result == "detected":
        return {
            "rule": "Salmonella Absence",
            "status": "FLAG",
            "reason": (
                "Salmonella detected in lab report. EU regulation mandates complete absence in 25g. "
                "Shipment will be rejected or destroyed at port."
            )
        }
    else:
        return {
            "rule": "Salmonella Absence",
            "status": "FLAG",
            "reason": f"Salmonella result value '{salmonella_result}' is unrecognised. Must be 'absent' or 'detected'."
        }


def rule_lab_accreditation(shipment: dict) -> dict:
    """
    Rule 4: Lab report must be issued by an ISO/IEC 17025 accredited laboratory.
    Regulation: Commission Implementing Regulation (EU) 2019/1793, Article 4.
    """
    docs = shipment.get("documents", {})
    lab_report = docs.get("lab_report", {})

    if not lab_report.get("present", False):
        return {
            "rule": "Lab Accreditation",
            "status": "FLAG",
            "reason": "Lab report is missing. Cannot verify lab accreditation status."
        }

    issuing_lab = lab_report.get("issuing_lab", "").strip()

    if not issuing_lab:
        return {
            "rule": "Lab Accreditation",
            "status": "FLAG",
            "reason": "Issuing laboratory name is not declared in the lab report."
        }

    if issuing_lab in ACCREDITED_LABS:
        return {
            "rule": "Lab Accreditation",
            "status": "PASS",
            "reason": f"'{issuing_lab}' is a recognised ISO/IEC 17025 accredited laboratory."
        }
    else:
        return {
            "rule": "Lab Accreditation",
            "status": "FLAG",
            "reason": (
                f"'{issuing_lab}' is not recognised as an ISO/IEC 17025 accredited laboratory. "
                "Results from non-accredited labs are rejected under Regulation (EU) 2019/1793."
            )
        }


def rule_port_specific(shipment: dict) -> dict:
    """
    Rule 5: Port-specific compliance checks.
    Hamburg and Bremerhaven require additional sustainability and traceability proofs
    for sensitive products like cocoa and nuts.
    """
    port = shipment.get("destination_port", "").strip().lower()
    product = shipment.get("product_type", "").strip().lower()

    if port not in PORT_RULES:
        return {
            "rule": "Port-Specific Rules",
            "status": "FLAG",
            "reason": f"Destination port '{port}' is not in the supported corridor list. Supported: {list(PORT_RULES.keys())}."
        }

    port_config = PORT_RULES[port]

    if port_config["requires_sustainability_proof"] and product in SUSTAINABILITY_SENSITIVE_PRODUCTS:
        docs = shipment.get("documents", {})
        has_sustainability = docs.get("sustainability_certificate", {}).get("present", False)

        if not has_sustainability:
            return {
                "rule": "Port-Specific Rules",
                "status": "FLAG",
                "reason": (
                    f"Destination port '{port}' requires a sustainability/traceability certificate "
                    f"for '{product}'. Document is missing."
                )
            }

    return {
        "rule": "Port-Specific Rules",
        "status": "PASS",
        "reason": f"All port-specific requirements for '{port}' are satisfied."
    }


# ──────────────────────────────────────────────
# MAIN VALIDATION ENGINE
# ──────────────────────────────────────────────

def validate_shipment(shipment: dict) -> dict:
    """
    Runs all validation rules against a shipment input.
    Returns an overall PASS or FLAG with a full rule-level breakdown.
    """
    rules = [
        rule_hs_code_match,
        rule_phytosanitary_certificate,
        rule_salmonella_absent,
        rule_lab_accreditation,
        rule_port_specific,
    ]

    results = [rule(shipment) for rule in rules]

    flags = [r for r in results if r["status"] == "FLAG"]
    overall_status = "FLAG" if flags else "PASS"

    return {
        "shipment_id": shipment.get("shipment_id", "N/A"),
        "product": shipment.get("product_type", "N/A"),
        "destination": shipment.get("destination_port", "N/A"),
        "overall_status": overall_status,
        "total_rules_checked": len(results),
        "total_flags": len(flags),
        "rule_results": results,
        "summary": (
            "All checks passed. Shipment is cleared for departure."
            if overall_status == "PASS"
            else f"{len(flags)} issue(s) detected. Shipment must not depart until all flags are resolved."
        )
    }
