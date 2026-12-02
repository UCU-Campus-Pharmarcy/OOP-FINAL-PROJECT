# Desktop screenshots: current local application

Captured on 2 December 2026 from a disposable `PharmacyApp` workspace using fictional fixtures. The application used its compact layout and the normal current source. The screenshots do not show the saved personal working database.

| Image | What was actually observed |
| --- | --- |
| [Medicines](medicines.jpg) | Registration fields, type choices, catalogue/search and save/clear controls. |
| [Branches](branches.jpg) | Three branch labels and real IDs, including alphabetical order differing from ID order. |
| [Receive stock](receive-stock.jpg) | Main Campus inventory with six medicine balances and reorder warning rows. |
| [New prescription](new-prescription.jpg) | Fictional patient/branch/prescriber inputs, medicine/quantity fields, empty draft and save/remove controls. |
| [Dispense](dispense.jpg) | Pending and Dispensed fictional records, with both actions disabled when no record is selected. |
| [Empty low-stock report](low-stock-empty.jpg) | Hostel Clinic has no tracked low-stock rows; explanatory empty state is visible. |
| [Populated low-stock report](low-stock-populated.jpg) | Main Campus includes a below-threshold row, an out-of-stock row and an exact-threshold row. |

[Capture metadata and image hashes](../desktop-review.json) records the scope. [The fixture launcher](../screenshot-fixture.py) creates temporary sample data, opens the app, and removes that temporary database when the window closes. Run it from the project folder with `py -3.11 -B docs/evidence/screenshot-fixture.py`.

These captures establish visual navigation and report observations. They do not establish completion of every manual acceptance input, a student's individual feature demonstration, or an oral defence. The separately recorded automated tests provide behavioural regression evidence.
