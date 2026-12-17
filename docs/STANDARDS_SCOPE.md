# Standards Scope (IEC & UL Separated)

VoltForge maintains strictly separated IEC and UL tracks (`backend/app/engines/standards.py`) and never embeds copyrighted standard text.

## IEC Track Scope
- **IEC 61439-1 / 61439-2**: Assembly construction, clearances, temperature rise, routine & design verification metadata (`NOT_VERIFIED` in software; physical tests required).
- **IEC 60947-1**: General LV switchgear definitions.
- **IEC 60947-2**: Circuit breaker / MPCB breaking capacity (`Icu >= Isc`).
- **IEC 60947-3**: Main load-break disconnect / padlockable isolation.
- **IEC 60947-4-1**: AC-3 contactor sizing, overload relay setting, Type 1 / Type 2 coordination (`NOT_VERIFIED` without manufacturer tables).
- **IEC 60947-5-1**: Control pushbuttons & auxiliary contacts.

## UL Track Scope
- **UL 508A**: Industrial Control Panels scope & shop inspection (`PENDING_PHYSICAL_VERIFICATION`).
- **UL 508A Supplement SA**: Component UL listing/acceptability evidence checks.
- **UL 508A Supplement SB**: Panel SCCR determination (`UNKNOWN` / `NOT_VERIFIED` without verified component/combination SCCR files).
- **NFPA 70 NEC Article 430**: Motor feeder context (subject to local AHJ edition).
