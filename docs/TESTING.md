# Testing and reproducible evidence

The prescriber-code update adds a dispensing pop-up and three seeded approved codes. Its [recorded run](evidence/prescriber-code-tests.txt) passes **64 tests with zero skips**, including the wrong-code rollback, pop-up cancellation and accepted-code paths. The [new source manifest](evidence/prescriber-code-verification.json) identifies the tested files. The 62-test output and source-hash manifest below remain the earlier 2 December snapshot.

## Verified local source

On 2 December 2026 at 13:21 East Africa Time, the current local working copy passed **62 automated tests with zero skips**. The environment was Python 3.11.9, SQLite 3.45.1 and Windows. This includes nine real-widget Tkinter tests with withdrawn windows and mocked message dialogs. These are automated interaction checks, rather than a record of a student's live demonstration.

- [Complete test output](evidence/automated-tests.txt)
- [Environment, command, timing and source SHA256 manifest](evidence/verification.json)
- [Actual atomic-dispensing demonstration output](evidence/atomic-dispensing-demo.txt)
- [Local database migration and record-preservation receipt](evidence/price-migration.json)
- [Current desktop screenshots and observed scope](evidence/screenshots/README.md)
- [HTML guide offline, source-matching and browser QA](evidence/html-guide-qa.json)
- [Defects, fixes and regression checks](DEFECTS.md)
- [Requirements and design](DESIGN.md)

The manifest describes the local source as it stood when verification ran, before these changes were committed, based on commit `d111e3290fae10e86d4806bb0280e2f127a547c6`. That commit ID is provenance for the starting point, not a claim that it contains the current changes. Re-run the suite and regenerate evidence when application source changes. Historical 16-, 39- and 48-test results elsewhere describe their own earlier snapshots.

## Commands

From the project folder on Windows:

```powershell
py -3.11 -B -m unittest discover -s tests -v
py -3.11 -B demo_atomic_dispensing.py
```

The test suite and transaction demonstration use temporary SQLite databases. They do not initialize or seed the normal desktop database. The GUI tests require a working Tk/Tcl installation and display; if unavailable, the GUI class is skipped and the unittest summary reports that fact. The recorded verification has zero skipped tests.

To capture a subsequent test run in PowerShell, keeping the old evidence until the new run finishes:

```powershell
py -3.11 -B -m unittest discover -s tests -v 2>&1 | Tee-Object -FilePath "$env:TEMP\campus-pharmacy-tests.txt"
```

Use a new output filename when retaining another run. The existing evidence files should continue to describe the source and time recorded in their manifest.

## Coverage and observed results

Every result in this table is backed by the recorded automated run. Inputs are fictional fixtures created by the corresponding tests.

| Check | Expected and observed outcome | Regression evidence |
| --- | --- | --- |
| Medicine code and price | Normalized code saves once; duplicates, zero/negative/unsupported prices and invalid reorder counts are rejected without additional records. | `test_medicines.MedicineTests.test_duplicate_code_preserves_original`, `test_invalid_prices_save_no_records`, `test_fields_and_reorder_level_are_validated` |
| OOP policy | SQLite reconstruction returns ordinary and controlled subclasses whose authorisation methods give different answers. | `test_medicines.MedicineTests.test_loaded_subclasses_have_distinct_polymorphic_policy` |
| Branch isolation | A receipt updates only the chosen branch, using its database ID; new quantities survive a new connection. | `test_database.DatabaseTests.test_receipts_are_branch_specific_and_survive_reopen`, `test_gui.PharmacyGuiTests.test_registration_and_receipts_use_actual_branch_ids` |
| Invalid receipt | Zero, negative, boolean, fractional, text and out-of-range service quantities are rejected; balance stays unchanged. | `test_database.DatabaseTests.test_receipt_rejects_invalid_amounts_without_changing_stock` |
| Ordinary prescription | A blank or unapproved prescriber code does not block an ordinary-only dispense. | `test_pharmacy.PharmacyTests.test_ordinary_prescriptions_allow_blank_and_unapproved_prescribers` |
| Controlled prescription | An unlisted, missing or removed prescriber cannot authorise controlled dispensing; stock and Pending status are retained. | `test_pharmacy.PharmacyTests.test_controlled_prescriptions_check_allow_list_at_dispense`, `test_removed_prescriber_cannot_authorize_a_pending_controlled_prescription` |
| Multi-line save | Patient, actual branch ID, prescriber and both lines save; the successful GUI callback clears the draft. | `test_gui.PharmacyGuiTests.test_two_line_save_and_dispense_refresh_the_saved_record` |
| Draft failure | Removing a draft line stays synchronized with its table. A failed save retains the remaining draft and creates no prescription. | `test_gui.PharmacyGuiTests.test_remove_line_and_failed_save_preserve_the_remaining_draft` |
| Successful dispense | All lines deduct at the selected branch and status becomes Dispensed; other branch balances stay unchanged. | `test_prescriptions.PrescriptionTests.test_multi_line_dispense_changes_selected_branch_and_status` |
| Later-line shortage | MED001's tentative deduction is undone when MED002 is short. Both balances and Pending status are unchanged; a receipt permits a later successful retry. | `test_prescriptions.PrescriptionTests.test_second_line_failure_rolls_back_and_retry_can_succeed` |
| Failed final status write | A temporary test trigger observes both uncommitted deductions, then aborts the status update. All deductions roll back and retry succeeds after removing the trigger. | `test_prescriptions.PrescriptionTests.test_status_update_failure_rolls_back_stock_and_allows_retry` |
| Concurrent requests | Two attempts at the same prescription produce one success and one rejection, with a single stock deduction. | `test_prescriptions.PrescriptionTests.test_concurrent_dispense_reduces_stock_only_once` |
| Terminal states | Dispensed and Cancelled prescriptions reject further dispensing. Cancelling a dispensed prescription is rejected. | `test_pharmacy.PharmacyTests.test_repeat_dispense_leaves_stock_unchanged`, `test_prescriptions.PrescriptionTests.test_cancelled_prescription_rejects_dispense_and_repeat_cancellation`, `test_dispensed_prescription_rejects_cancellation` |
| Cancellation confirmation | Confirming a Pending cancellation saves Cancelled without stock changes; declining keeps Pending. Terminal-state controls are disabled. | `test_gui.PharmacyGuiTests.test_confirmed_cancellation_changes_pending_status_without_stock_changes`, `test_declining_cancellation_preserves_pending_status_and_stock`, `test_dispensed_prescription_cannot_be_cancelled_through_the_callback` |
| Low-stock boundary | A tracked branch row at the reorder level or zero is included; one above, another branch's row and untracked medicines are excluded. | `test_low_stock.LowStockTests.test_threshold_is_inclusive_and_one_above_is_excluded`, `test_zero_after_dispensing_is_reported_at_zero_reorder_level`, `test_untracked_items_and_other_branch_rows_are_excluded` |
| Persistence and repeated setup | New connections retain saved data, and repeated initialization/seed preserves balances and existing records. | `test_database.DatabaseTests.test_reinitialization_and_seed_preserve_existing_balances`, `test_pharmacy.PharmacyTests.test_seed_initialization_preserves_user_data_and_is_idempotent` |
| Legacy price constraint | An earlier `>= 0` medicine table becomes `> 0`; all six tables' records, explicit indexes, trigger behaviour and foreign-key links remain intact. Direct zero-price SQL writes fail afterwards. | `test_database.MedicinePriceMigrationTests.test_upgrade_preserves_all_records_and_rejects_zero_at_sqlite_layer` |
| Upgrade safety | Repeating the upgrade preserves schema/data. Invalid legacy prices stop setup. A later injected failure restores the original schema and all records. | `test_database.MedicinePriceMigrationTests.test_repeated_upgrade_preserves_schema_and_records`, `test_invalid_legacy_price_stops_upgrade_without_changing_schema_or_records`, `test_failure_after_rebuild_rolls_back_the_original_table_and_all_records` |

## Transaction demonstration

The recorded demonstration is a real run of `demo_atomic_dispensing.py` against temporary fictional seed data.

| Stage | MED001 at Cedar | MED002 at Cedar | Prescription status |
| --- | ---: | ---: | --- |
| Save a request for MED001 x2 and MED002 x13 | 24 | 12 | Pending |
| Attempt dispensing; second line is short | 24 | 12 | Pending |
| Receive one additional MED002 unit | 24 | 13 | Pending |
| Retry successfully | 22 | 0 | Dispensed |
| Attempt dispensing again | 22 | 0 | Dispensed |
| Save and cancel another prescription | 22 | 0 | Cancelled for the new prescription |

## Desktop acceptance checklist

This section supplies repeatable desktop steps. On 2 December 2026, an agent-operated run exercised the real Tk widgets against a disposable fictional database and passed all ten checks below; [the observation record](evidence/desktop-acceptance.json) states the method and outcome for each. Message dialogs were captured programmatically so the run could proceed without a person clicking through. This is separate from the 62-test automated suite and from a student's individual oral demonstration. The earlier [desktop visual review](evidence/desktop-review.json) captured all six workspaces and report states. For a later human run, use fresh codes and branch names and record its own observations. Start with `py db.py --seed`, then `py gui.py`; seeding adds missing sample rows and does not reset existing balances.

Use fictional IDs such as `DEMO-ACCEPT-001`. For predictable quantities, create fresh medicines `ACCEPT-A-ORD` (Ordinary, price 12.50, reorder 5) and `ACCEPT-Z-CTL` (Controlled, price 25.00, reorder 3), and two new branches named `Acceptance North` and `Acceptance South`. If any name/code is already used, choose a new suffix. Keep the ordinary code alphabetically before the controlled code: dispensing processes stored lines by medicine code, so the shortage case below deliberately fails after the first tentative deduction.

| Check | Steps | Expected result | Agent-operated desktop observation |
| --- | --- | --- | --- |
| Six workspaces | Open Medicines, Branches, Receive stock, New prescription, Dispense and Low-stock report. Resize within the supported minimum. During draft entry, switch away with one unsaved line and return. | Forms, tables and action buttons remain reachable; the unsaved draft survives navigation. | Pass: six rendered at 1280×800; the line survived navigation and could be removed. |
| Medicine validation | Try zero price, then save valid ACCEPT-A-ORD and ACCEPT-Z-CTL. Try their codes again. | Clear Campus Pharmacy message for invalid price and duplicate; catalogue has one record per code. | Pass: errors appeared; both codes saved once. |
| Branch receipts | Receive 10 ACCEPT-A-ORD at North and 3 at South. Try quantities 0, -1 and 2.5. | Balances remain 10 and 3 after rejection cases. | Pass: invalid amounts were rejected; balances remained 10 and 3. |
| Ordinary dispense | At North create a prescription for ACCEPT-A-ORD x2 with a fictional patient ID and blank prescriber, then dispense it. | North becomes 8; South stays 3; prescription becomes Dispensed. | Pass: North 8, South 3, status Dispensed. |
| Repeat prevention | Select that Dispensed record. | Dispense selected and Cancel selected are disabled. The command-line demonstration separately proves the service rejection. | Pass: both actions disabled. |
| Controlled rejection | Receive 2 ACCEPT-Z-CTL at North. Save a prescription for one unit with BAD001 as prescriber and attempt dispensing. | Authorisation message; ACCEPT-Z-CTL stays 2 and prescription stays Pending. | Pass: authorization error; stock 2 and Pending. |
| Later-line rollback | At North save lines ACCEPT-A-ORD x1 and ACCEPT-Z-CTL x3 using fictional approved code DR001. | Dispensing fails on the second stored line; both balances remain 8 and 2, and status stays Pending. | Pass: shortage error; balances 8 and 2, status Pending. |
| Cancellation | Save another ordinary prescription, select Cancel selected and decline once; then confirm. | Decline preserves Pending. Confirmation saves Cancelled without stock deduction; both action buttons become disabled. | Pass: decline kept Pending; confirm set Cancelled, stock 8, controls disabled. |
| Low-stock boundary | South has ACCEPT-A-ORD quantity 3, reorder 5. Receive 2 there and refresh the report, then receive one more. | Listed at 3, still listed at 5, excluded at 6. | Pass: listed at 3 and 5; absent at 6. |
| Restart | Close and reopen the ordinary application using the same database. | Medicines, branches, stock and prescription statuses reload. Unsaved drafts are not persisted. | Pass: records and statuses reloaded; draft was empty. |

Prescriber DR001 is the project's fictional approved sample, not a real clinician. Only fictional patient/prescriber data belongs in the submission. The separate timed individual oral defence and final report are outside this testing record.
