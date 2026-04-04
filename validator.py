"""
Culbridge Export Compliance Validation Engine v2.0
Data-driven, deterministic rule-based validation for EU-bound shipments.
Each rule returns a clear PASS or FLAG with traceable regulation references.
"""

import json
import sys
import argparse
from datetime import date
from pathlib import Path


# ──────────────────────────────────────────────
# CONFIGURATION LOADING
# ──────────────────────────────────────────────

def load_json_config(filename: str) -> dict:
    """Load configuration from JSON file."""
    config_path = Path(__file__).parent / filename
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Configuration file '{filename}' not found.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in '{filename}': {e}")
        sys.exit(1)


# Load configurations
RULES_CONFIG = load_json_config('rules_config.json')
LABS_CONFIG = load_json_config('accredited_labs.json')


# ──────────────────────────────────────────────
# UTILITY FUNCTIONS
# ──────────────────────────────────────────────

def normalize_hs_code(hs_code: str) -> str:
    """
    Normalize HS code to canonical format (digits only).
    Strips spaces, dots, and any non-digit characters.
    """
    if not hs_code:
        return ""
    return ''.join(c for c in hs_code if c.isdigit())


def get_rule_config(rule_id: str) -> dict:
    """Get rule configuration by rule_id."""
    for rule in RULES_CONFIG['rules']:
        if rule['rule_id'] == rule_id:
            return rule
    return None


def format_regulation_reference(regulation: dict) -> str:
    """Format regulation reference for output."""
    return (
        f"{regulation['regulation_id']}, "
        f"{regulation['legal_reference']}, "
        f"Version: {regulation['version']}"
    )


# ──────────────────────────────────────────────
# INDIVIDUAL VALIDATION RULES
# ──────────────────────────────────────────────

def rule_hs_code_match(shipment: dict) -> dict:
    """
    Rule 1: HS code must match the declared product type.
    """
    rule_config = get_rule_config('hs_code_match')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    product = shipment.get("product_type", "").strip().lower()
    hs_code_input = shipment.get("hs_code", "").strip()
    hs_code_normalized = normalize_hs_code(hs_code_input)
    
    hs_mappings = rule_config['hs_code_mappings']
    regulation = rule_config['regulation']
    
    if product not in hs_mappings:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Product type '{product}' is not in the supported product list. "
                f"Cannot validate HS code."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    valid_codes = [normalize_hs_code(code) for code in hs_mappings[product]]
    
    if hs_code_normalized in valid_codes:
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": (
                f"HS code {hs_code_input} correctly matches product type '{product}'. "
                f"Normalized: {hs_code_normalized}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    else:
        expected_canonical = hs_mappings[product][0]
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"HS code {hs_code_input} does not match product type '{product}'. "
                f"Expected: {expected_canonical}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }


def rule_phytosanitary_certificate(shipment: dict) -> dict:
    """
    Rule 2: A valid Phytosanitary certificate must be present and not expired.
    """
    rule_config = get_rule_config('phytosanitary_certificate')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    regulation = rule_config['regulation']
    docs = shipment.get("documents", {})
    cert = docs.get("phytosanitary_certificate", {})
    
    if not cert.get("present", False):
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": f"Phytosanitary certificate is missing. Required under {regulation['regulation_id']}.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    expiry_str = cert.get("expiry_date", "")
    if not expiry_str:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": "Phytosanitary certificate has no expiry date declared. Cannot confirm validity.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    try:
        expiry_date = date.fromisoformat(expiry_str)
    except ValueError:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": f"Phytosanitary certificate expiry date format is invalid: '{expiry_str}'. Use YYYY-MM-DD.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    if expiry_date < date.today():
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": f"Phytosanitary certificate expired on {expiry_str}. An up-to-date certificate is required.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    return {
        "rule": rule_config['rule_name'],
        "status": "PASS",
        "reason": f"Phytosanitary certificate is present and valid until {expiry_str}.",
        "regulation_id": regulation['regulation_id'],
        "legal_reference": regulation['legal_reference'],
        "version": regulation['version']
    }


def rule_salmonella_absent(shipment: dict) -> dict:
    """
    Rule 3: Salmonella must be completely absent in 25g sample.
    Only applies to specific products (sesame seeds, groundnuts).
    """
    rule_config = get_rule_config('salmonella_absence')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    product = shipment.get("product_type", "").strip().lower()
    applicable_products = rule_config.get('applicable_products', [])
    regulation = rule_config['regulation']
    
    # Skip if product not in scope
    if product not in applicable_products:
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": f"Salmonella testing not required for '{product}'.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    docs = shipment.get("documents", {})
    lab_report = docs.get("lab_report", {})
    
    if not lab_report.get("present", False):
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Lab report is missing. A Salmonella test report is mandatory for '{product}' "
                f"under {regulation['regulation_id']}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    salmonella_result = lab_report.get("salmonella_result", "").strip().lower()
    
    if salmonella_result == "absent":
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": (
                f"Lab report confirms Salmonella absent in 25g sample. "
                f"Meets EU zero-tolerance requirement."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    elif salmonella_result == "detected":
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Salmonella detected in lab report. {regulation['regulation_id']} mandates "
                f"complete absence in 25g. Shipment will be rejected or destroyed at port."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    else:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Salmonella result value '{salmonella_result}' is unrecognised. "
                f"Must be 'absent' or 'detected'."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }


def rule_lab_accreditation(shipment: dict) -> dict:
    """
    Rule 4: Lab report must be issued by an ISO/IEC 17025 accredited laboratory.
    """
    rule_config = get_rule_config('lab_accreditation')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    regulation = rule_config['regulation']
    docs = shipment.get("documents", {})
    lab_report = docs.get("lab_report", {})
    
    if not lab_report.get("present", False):
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": "Lab report is missing. Cannot verify lab accreditation status.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    issuing_lab = lab_report.get("issuing_lab", "").strip()
    
    if not issuing_lab:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": "Issuing laboratory name is not declared in the lab report.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    # Check against accredited labs database
    accredited_labs = {lab['name']: lab for lab in LABS_CONFIG['labs']}
    
    if issuing_lab in accredited_labs:
        lab_info = accredited_labs[issuing_lab]
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": (
                f"'{issuing_lab}' is a recognised {lab_info['iso_standard']} accredited laboratory. "
                f"Accreditation: {lab_info['accreditation_body']} #{lab_info['accreditation_number']}. "
                f"Source: {lab_info['source_url']}"
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    else:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"'{issuing_lab}' is not recognised as an ISO/IEC 17025 accredited laboratory. "
                f"Results from non-accredited labs are rejected under {regulation['regulation_id']}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }


def rule_country_specific(shipment: dict) -> dict:
    """
    Rule 5: Country-specific compliance checks.
    Member states like Germany require additional sustainability and traceability proofs.
    """
    rule_config = get_rule_config('country_specific')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    regulation = rule_config['regulation']
    country = shipment.get("destination_country", "").strip().lower()
    product = shipment.get("product_type", "").strip().lower()
    
    country_rules = rule_config.get('country_rules', {})
    
    if country not in country_rules:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Destination country '{country}' is not in the supported EU member state list. "
                f"Supported: {list(country_rules.keys())}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    country_config = country_rules[country]
    
    if country_config['requires_sustainability_proof'] and product in country_config['applicable_products']:
        docs = shipment.get("documents", {})
        has_sustainability = docs.get("sustainability_certificate", {}).get("present", False)
        
        if not has_sustainability:
            return {
                "rule": rule_config['rule_name'],
                "status": "FLAG",
                "reason": (
                    f"Destination country '{country.upper()}' requires a sustainability/traceability certificate "
                    f"for '{product}'. Document is missing."
                ),
                "regulation_id": regulation['regulation_id'],
                "legal_reference": regulation['legal_reference'],
                "version": regulation['version']
            }
    
    return {
        "rule": rule_config['rule_name'],
        "status": "PASS",
        "reason": f"All country-specific requirements for '{country.upper()}' are satisfied.",
        "regulation_id": regulation['regulation_id'],
        "legal_reference": regulation['legal_reference'],
        "version": regulation['version']
    }


def rule_eudr_compliance(shipment: dict) -> dict:
    """
    Rule 6: EUDR Deforestation-Free Compliance.
    Products in EUDR scope require deforestation-free certificate.
    """
    rule_config = get_rule_config('eudr_compliance')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    regulation = rule_config['regulation']
    product = shipment.get("product_type", "").strip().lower()
    eudr_scope = rule_config.get('eudr_scope_products', [])
    
    # Skip if product not in EUDR scope
    if product not in eudr_scope:
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": f"Product '{product}' is not in EUDR scope. No deforestation certificate required.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    docs = shipment.get("documents", {})
    has_eudr_cert = docs.get("eudr_certificate", {}).get("present", False)
    
    if not has_eudr_cert:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Product '{product}' is in EUDR scope and requires a deforestation-free certificate. "
                f"Certificate is missing. Required under {regulation['regulation_id']}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    return {
        "rule": rule_config['rule_name'],
        "status": "PASS",
        "reason": f"EUDR deforestation-free certificate is present for '{product}'.",
        "regulation_id": regulation['regulation_id'],
        "legal_reference": regulation['legal_reference'],
        "version": regulation['version']
    }


def rule_mrl_compliance(shipment: dict) -> dict:
    """
    Rule 7: Maximum Residue Level (MRL) Compliance.
    Pesticide residues must not exceed EU MRL thresholds.
    """
    rule_config = get_rule_config('mrl_compliance')
    
    if not rule_config or not rule_config['enabled']:
        return None
    
    regulation = rule_config['regulation']
    product = shipment.get("product_type", "").strip().lower()
    
    docs = shipment.get("documents", {})
    lab_report = docs.get("lab_report", {})
    
    if not lab_report.get("present", False):
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": "No lab report provided. MRL check skipped.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    pesticide_residues = lab_report.get("pesticide_residues", {})
    
    if not pesticide_residues:
        return {
            "rule": rule_config['rule_name'],
            "status": "PASS",
            "reason": "No pesticide residue data in lab report. MRL check skipped.",
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    mrl_thresholds = rule_config.get('mrl_thresholds', {})
    violations = []
    
    for pesticide, measured_value in pesticide_residues.items():
        if pesticide in mrl_thresholds:
            product_limits = mrl_thresholds[pesticide]
            if product in product_limits:
                limit = product_limits[product]
                if measured_value > limit:
                    violations.append(
                        f"{pesticide}: {measured_value} mg/kg (limit: {limit} mg/kg)"
                    )
    
    if violations:
        return {
            "rule": rule_config['rule_name'],
            "status": "FLAG",
            "reason": (
                f"Pesticide residue levels exceed EU MRL thresholds: {', '.join(violations)}. "
                f"Shipment will be rejected under {regulation['regulation_id']}."
            ),
            "regulation_id": regulation['regulation_id'],
            "legal_reference": regulation['legal_reference'],
            "version": regulation['version']
        }
    
    return {
        "rule": rule_config['rule_name'],
        "status": "PASS",
        "reason": "All pesticide residue levels are within EU MRL thresholds.",
        "regulation_id": regulation['regulation_id'],
        "legal_reference": regulation['legal_reference'],
        "version": regulation['version']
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
        rule_country_specific,
        rule_eudr_compliance,
        rule_mrl_compliance,
    ]
    
    results = []
    for rule_func in rules:
        result = rule_func(shipment)
        if result:  # Only include enabled rules
            results.append(result)
    
    flags = [r for r in results if r["status"] == "FLAG"]
    overall_status = "FLAG" if flags else "PASS"
    
    return {
        "shipment_id": shipment.get("shipment_id", "N/A"),
        "product": shipment.get("product_type", "N/A"),
        "destination_country": shipment.get("destination_country", "N/A"),
        "destination_port": shipment.get("destination_port", "N/A"),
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


# ──────────────────────────────────────────────
# CLI INTERFACE
# ──────────────────────────────────────────────

def print_colored(text: str, color: str):
    """Print colored text to terminal."""
    colors = {
        'green': '\033[92m',
        'red': '\033[91m',
        'yellow': '\033[93m',
        'blue': '\033[94m',
        'reset': '\033[0m',
        'bold': '\033[1m'
    }
    print(f"{colors.get(color, '')}{text}{colors['reset']}")


def print_result_cli(result: dict):
    """Print validation result in a clean, color-coded CLI format."""
    print("\n" + "=" * 80)
    print_colored("CULBRIDGE EXPORT COMPLIANCE VALIDATION RESULT", 'bold')
    print("=" * 80)
    
    print(f"\nShipment ID       : {result['shipment_id']}")
    print(f"Product           : {result['product']}")
    print(f"Destination       : {result['destination_country'].upper()} ({result['destination_port']})")
    print(f"Rules Checked     : {result['total_rules_checked']}")
    print(f"Flags Raised      : {result['total_flags']}")
    
    # Overall status with color
    status = result['overall_status']
    if status == "PASS":
        print_colored(f"\nOVERALL STATUS    : ✓ {status}", 'green')
    else:
        print_colored(f"\nOVERALL STATUS    : ✗ {status}", 'red')
    
    print_colored(f"\nSummary: {result['summary']}", 'yellow')
    
    print("\n" + "-" * 80)
    print_colored("RULE-BY-RULE BREAKDOWN", 'bold')
    print("-" * 80)
    
    for r in result["rule_results"]:
        status_icon = "✓" if r["status"] == "PASS" else "✗"
        status_color = "green" if r["status"] == "PASS" else "red"
        
        print_colored(f"\n[{status_icon}] {r['rule']}: {r['status']}", status_color)
        print(f"    Reason: {r['reason']}")
        print(f"    Regulation: {r['regulation_id']}")
        print(f"    Reference: {r['legal_reference']}")
        print(f"    Version: {r['version']}")
    
    print("\n" + "=" * 80 + "\n")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Culbridge Export Compliance Validation Engine',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python validator.py --input sample_shipment.json
  python validator.py --input my_shipment.json --output result.json
        """
    )
    parser.add_argument(
        '--input',
        required=True,
        help='Path to shipment JSON file'
    )
    parser.add_argument(
        '--output',
        help='Optional: Save result to JSON file'
    )
    
    args = parser.parse_args()
    
    # Load shipment data
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            shipment = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Input file '{args.input}' not found.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in '{args.input}': {e}")
        sys.exit(1)
    
    # Run validation
    result = validate_shipment(shipment)
    
    # Print to terminal
    print_result_cli(result)
    
    # Save to file if requested
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2)
        print(f"Result saved to: {args.output}\n")


if __name__ == "__main__":
    main()
