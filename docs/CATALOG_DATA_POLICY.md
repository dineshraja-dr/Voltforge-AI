# Component Catalog Data Policy (`2026.11-v1`)

Implemented in `backend/app/engines/catalog.py` across 10 categories:
MPCB, Circuit Breaker, Contactor, Overload Relay, Disconnect Switch, Power Supply, Control Device, Auxiliary Contact, Terminal Block, and Enclosure.

## Honesty & Evidence Rules
- Every component records `manufacturer`, `model`, `series`, `ratings`, `dimensions_mm`, `datasheet_url`, `source`, `revision`, `date_verified`, `iec_evidence`, `ul_evidence`, `data_status`, and `verification_status`.
- **Verified Manufacturer References** (`data_status = "verified_manufacturer_ref"`) cite real catalog series (e.g., Schneider TeSys GV2/LC1D/LRD, Siemens SIRIUS 3RV2/3RT2/3RB3, ABB OT, Phoenix Contact UT) and mark `verification_status = "PARTIAL_DATA"` when project-specific PDFs/test certificates are not attached locally.
- **Illustrative Placeholders** (`data_status = "illustrative_placeholder"`) are explicitly labeled `ILLUSTRATIVE - NOT MANUFACTURER CERTIFIED` and trigger `REVIEW_REQUIRED` / `NOT_VERIFIED` flags.
- VoltForge never invents UL file numbers, Type 1/2 coordination tables, or component ratings.
