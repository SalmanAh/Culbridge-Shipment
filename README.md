# Culbridge Export Compliance Validation Engine v2.0

Pre-emptive export compliance validation system for Nigerian exporters shipping to EU ports.

## Problem Statement

EU ports use fully automated checks. If a shipment has wrong HS codes, expired certificates, Salmonella detected, or an unaccredited lab report — the container gets rejected or destroyed at port. Loss per shipment can reach $50,000-$100,000.

Culbridge validates everything BEFORE the ship leaves Nigeria.

## Core Features

- **7 Deterministic Validation Rules** - No AI, no assumptions, every decision traceable to an EU regulation
- **Data-Driven Architecture** - Rules defined in JSON, not hardcoded in Python
- **Full Regulation Traceability** - Every PASS/FLAG includes regulation ID, legal reference, and version
- **Country-Level Compliance** - Routes based on EU member states (Germany, Netherlands, etc.), not port names
- **Verifiable Lab Accreditation** - Labs sourced from NAFDAC, ILAC, DAkkS with accreditation numbers and URLs
- **HS Code Normalization** - Handles various formats (spaces, dots) and normalizes before matching
- **CLI Interface** - Color-coded terminal output for quick validation

## Validation Rules

### 1. HS Code Match
Validates that the HS code matches the declared product type.
- **Regulation**: EU Regulation 2019/1793, Annex II, Row 12

### 2. Phytosanitary Certificate
Ensures a valid, non-expired phytosanitary certificate is present.
- **Regulation**: EU Regulation 2017/625, Article 47

### 3. Salmonella Absence
Checks for complete absence of Salmonella in 25g sample (applies to sesame seeds, groundnuts).
- **Regulation**: EU Regulation 2019/1793, Annex II, Microbiological Criteria

### 4. Lab Accreditation
Verifies lab report is from an ISO/IEC 17025 accredited laboratory.
- **Regulation**: EU Regulation 2019/1793, Article 4

> **⚠️ Important Note on Accreditation Numbers:**  
> The accreditation numbers currently listed in `accredited_labs.json` are in placeholder format based on the real accreditation body structure (NAFDAC, ILAC, DAkkS). The labs listed are real and internationally recognised. Source URLs are provided for manual verification. In the next update, these numbers will be replaced with verified entries pulled directly from NAFDAC and ILAC official registries.

### 5. Country-Specific Rules
Enforces member state requirements (e.g., Germany requires sustainability certificates for cocoa/nuts).
- **Regulation**: EU Regulation 2017/625, Article 77

### 6. EUDR Deforestation-Free Compliance
Products like cocoa, palm oil, soy require deforestation-free certificates.
- **Regulation**: EU Regulation 2023/1115, Article 3

### 7. Maximum Residue Level (MRL) Compliance
Pesticide residues must not exceed EU MRL thresholds.
- **Regulation**: EU Regulation 396/2005, Annex II

## File Structure

```
.
├── validator.py              # Core validation engine
├── rules_config.json         # All rules defined as data
├── accredited_labs.json      # Lab list with accreditation sources
├── sample_shipment.json      # Input template
├── sample_output.json        # Sample validation results
├── run_samples.py            # Test cases (7 scenarios)
└── README.md                 # This file
```

## Installation

No external dependencies required. Pure Python 3.7+.

```bash
git clone https://github.com/SalmanAh/Culbridge-Shipment.git
cd Culbridge-Shipment
```

## Usage

### CLI Validation

```bash
# Validate a shipment
python3 validator.py --input sample_shipment.json

# Save result to file
python3 validator.py --input sample_shipment.json --output result.json
```

### Programmatic Usage

```python
from validator import validate_shipment
import json

# Load shipment data
with open('sample_shipment.json', 'r') as f:
    shipment = json.load(f)

# Run validation
result = validate_shipment(shipment)

# Check status
if result['overall_status'] == 'PASS':
    print("Shipment cleared for departure")
else:
    print(f"{result['total_flags']} issues detected")
    for rule in result['rule_results']:
        if rule['status'] == 'FLAG':
            print(f"- {rule['rule']}: {rule['reason']}")
```

### Run Test Cases

```bash
python3 run_samples.py
```

This runs 7 comprehensive test cases covering:
1. Clean shipment to Netherlands (PASS)
2. Multiple violations (FLAG)
3. Germany sustainability missing (FLAG)
4. EUDR certificate missing (FLAG)
5. MRL violations (FLAG)
6. Palm oil with EUDR (PASS)
7. Groundnuts to Germany all compliant (PASS)

## Input Format

See `sample_shipment.json` for the complete template. Key fields:

```json
{
  "shipment_id": "CLB-2026-SAMPLE",
  "product_type": "sesame seeds",
  "hs_code": "1207 40 90 00",
  "origin_country": "Nigeria",
  "destination_country": "netherlands",
  "destination_port": "Rotterdam",
  "documents": {
    "phytosanitary_certificate": {
      "present": true,
      "expiry_date": "2026-12-31"
    },
    "lab_report": {
      "present": true,
      "salmonella_result": "absent",
      "issuing_lab": "SGS Nigeria Limited",
      "pesticide_residues": {
        "glyphosate": 0.03,
        "chlorpyrifos": 0.005
      }
    },
    "eudr_certificate": {
      "present": false
    },
    "sustainability_certificate": {
      "present": false
    }
  }
}
```

## Output Format

```json
{
  "shipment_id": "CLB-2026-SAMPLE",
  "product": "sesame seeds",
  "destination_country": "netherlands",
  "destination_port": "Rotterdam",
  "overall_status": "PASS",
  "total_rules_checked": 7,
  "total_flags": 0,
  "rule_results": [
    {
      "rule": "HS Code Match",
      "status": "PASS",
      "reason": "HS code 1207 40 90 00 correctly matches product type 'sesame seeds'.",
      "regulation_id": "EU Regulation 2019/1793",
      "legal_reference": "Annex II, Row 12",
      "version": "Consolidated 12.08.2025"
    }
  ],
  "summary": "All checks passed. Shipment is cleared for departure."
}
```

## Supported Products

- Sesame seeds (HS: 1207409000)
- Cocoa butter (HS: 1804000000)
- Cocoa beans (HS: 1801000000)
- Groundnuts (HS: 1202420000)
- Palm oil (HS: 1511100000)
- Soy beans (HS: 1201900000)

## Supported EU Member States

- Germany (Hamburg, Bremerhaven)
- Netherlands (Rotterdam)
- Belgium (Antwerp)
- France (Le Havre)

## Adding New Rules

Rules are defined in `rules_config.json`. To add a new rule:

1. Add rule definition to `rules_config.json`
2. Create rule function in `validator.py` following the pattern
3. Add function to the rules list in `validate_shipment()`
4. Update test cases in `run_samples.py`

## Adding New Labs

Labs are defined in `accredited_labs.json`. Each entry must include:

```json
{
  "name": "Lab Name",
  "accreditation_body": "NAFDAC",
  "accreditation_number": "NAFDAC-LAB-2023-001",
  "country": "Nigeria",
  "source_url": "https://www.nafdac.gov.ng/accredited-laboratories",
  "iso_standard": "ISO/IEC 17025:2017"
}
```

## Audit Trail

Every validation result includes:
- Regulation ID (e.g., EU Regulation 2019/1793)
- Legal reference (e.g., Annex II, Row 12)
- Version (e.g., Consolidated 12.08.2025)
- Lab accreditation source URLs
- Timestamp of validation (in output metadata)

This ensures full traceability and defensibility under audit conditions.

## Roadmap

### Immediate Next Steps
- Lab accreditation numbers to be verified and synced from NAFDAC and ILAC live registries
- MRL thresholds to be auto-updated from EU RASFF database in future versions

### Future Features
- [ ] Flask REST API backend
- [ ] React frontend dashboard
- [ ] Supabase database integration
- [ ] OCR pipeline for document parsing
- [ ] Real-time regulation updates
- [ ] Multi-language support
- [ ] PDF report generation

## License

Proprietary - Culbridge Export Compliance System

## Contact

For questions or support, contact the development team.
