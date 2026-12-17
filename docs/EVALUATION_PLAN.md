# Evaluation & Benchmarking Plan (`backend/app/engines/evaluation.py`)

Benchmark suite executes real cases covering:
- `EVAL-01`: Complete brief (7.5 kW 415 V DOL IEC)
- `EVAL-02`: Incomplete brief (missing mandatory fields detected)
- `EVAL-03`: Ambiguous brief (uncertainty wording & missing operational parameters)
- `EVAL-04`: Contradictory brief (e.g., IEC IP65 enclosure on UL track)
- `EVAL-05`: Invalid inputs (negative kW rejected)
- `EVAL-06`: Unsupported design (VFD / Star-Delta flagged out of scope)
- `EVAL-07`: Catalog edge case (400 kW motor returns `NO_SUITABLE_CANDIDATE`)
- `EVAL-08`: Rule failure (50 kA fault on 15 kA MPCB -> `FAIL`)
- `EVAL-09`: Unknown evidence (missing fault level & nameplate -> `UNKNOWN`)

The fixed scenario pass rate is not presented as extraction accuracy, component accuracy, or compliance precision/recall. Those metrics remain `NOT EVALUATED` until a field-level gold-dataset scorer and adjudicated compliance confusion matrix are implemented. The benchmark reports deterministic absolute and relative sizing error against an unrounded analytical reference. Hallucination rate, unsupported compliance-claim rate, reviewer corrections, and time saved remain `NOT EVALUATED` until their corresponding adjudicated claim set or measured workflow dataset exists. Evaluation responses include the test-brief and gold-design dataset versions.
