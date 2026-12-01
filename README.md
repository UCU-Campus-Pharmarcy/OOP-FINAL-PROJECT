# CSC2105 Campus Pharmacy System

This Python application manages medicines, branch stock, fictional prescriptions, dispensing, and low-stock reports. It combines the five development branch histories with a shared service interface and a tkinter desktop application.

## Presentation and code explanation

The [presentation folder](presentation/README.md) contains the editable PowerPoint slides and an offline HTML guide explaining the Tkinter code. Download the HTML file and open it in a browser to use its search, source listings and presentation questions.

## Integrated components

| Area | Files and entry points |
| --- | --- |
| Medicine model | `medicines.py` defines abstract `Medicine`, `OrdinaryMedicine`, `ControlledMedicine`, registration, and row reconstruction. |
| Database and stock | `db.py`, `schema.sql`, and `stock.py` provide validated storage, migration, branch creation, receipt, and stock lookup. |
| Prescriptions | `prescriptions.py` creates, lists, dispenses, and cancels prescriptions and lists their medicine lines. |
| Desktop interface | `gui.py` connects eight callbacks and six tabs. `low_stock_view.py` embeds the reporting frame. |
| Reports and verification | `low_stock.py` supplies the branch report. The combined suite in `tests/` contains 48 tests. |

The medicine subclasses override their type and authorization policy. Dispensing reconstructs each medicine object and calls `requires_authorized_prescriber()` polymorphically before updating stock.

## Shared service contracts

The GUI and services use the same SQLite file beside `db.py`. The initializer reads `schema.sql` from that folder and upgrades older prescription tables.

```python
register_medicine(code, name, unit_price, reorder_level, medicine_type)
create_branch(name)
receive_stock(branch_id, medicine_code, quantity)
create_prescription(branch_id, prescriber_code, lines, patient_id="TEST-P001")
dispense_prescription(prescription_id)
cancel_prescription(prescription_id)
list_prescription_lines(prescription_id)
list_low_stock(branch_id)
```

Use keyword arguments when passing patient and prescriber identifiers. The second positional argument to `create_prescription` is the prescriber code, preserving the existing GUI contract. Blank prescribers normalize to `None`; controlled medicines require membership in the simulated allow-list at dispensing time. Older callers that omit `patient_id` receive the documented fictional legacy identifier.

Each service also accepts keyword-only `db_path` for isolated tests. The desktop app uses the default database file. `cancel_prescription` is a service entry point, while the current desktop buttons cover creation and dispensing.

## Run the application

Use Python 3.11 or later with tkinter installed. The application uses the Python standard library.

From the project folder, run the application.

```powershell
python gui.py
```

The application creates the SQLite database `pharmacy.db` when it starts.

Use the Register Medicine, Branches, Receive Stock, Create Prescription, Dispense, and Low Stock tabs to complete the pharmacy workflow. Use fictional patient IDs when creating prescriptions.

To load fictional sample data, run the following command before opening the application.

```powershell
python db.py --seed
```

The fictional sample prescriber code `DR001` authorizes controlled medicines. Ordinary medicines can be dispensed with a blank prescriber code.

Existing databases are upgraded when the application starts. Older prescription records without patient IDs receive fictional identifiers such as `FICTIONAL-LEGACY-1`.

## Run tests

The tests use temporary SQLite databases.

```powershell
python -m unittest discover -s tests -v
```

The combined suite covers medicine inheritance and validation, database constraints, branch stock, prescription state changes, simultaneous dispensing, low-stock thresholds, persistence, and migration rollback.

## Group integration on 1 December 2026

The integration includes the original histories of `member1-medicine`, `member2-database`, `MEMBER-3`, `member4-tkinter`, and `member-5-lowstock` through merge commits. Integration corrections aligned the validation helpers and medicine model, preserved the GUI prescription call, normalized module/test filenames, removed duplicated prescription definitions, added the missing line-list service, and fixed ordinary dispensing.

The integration includes the reporting branch's latest low-stock service, frame, and threshold tests. Historical task logs describe their own dated snapshots and test counts.

Codex assisted with compatibility corrections, migration and concurrency checks, documentation, and integration. The member development commits retain their original authors and dates.

## Manual demo checklist

1. Register an ordinary medicine using an unused code and reorder level 5. Check that a zero price is rejected before saving a valid positive price.
2. Create a branch using an unused name and verify that repeating the name is rejected.
3. Receive 5 units of the new medicine at that branch. Check that quantities 0, -1, and 2.5 are rejected.
4. Open Low Stock and select the branch. The medicine appears at quantity 5. Receive 1 more unit and return to Low Stock. It is now above the threshold and disappears from the list.
5. At a branch with enough stock, create a prescription with a fictional patient ID and two medicine lines. Use the seeded prescriber DR001 when including controlled MED002. Dispense it and check the Dispensed status.
6. Select the same prescription again and verify that a second dispense is rejected.
7. Create a controlled-medicine prescription with prescriber BAD001. Dispensing produces an authorization error and the prescription stays Pending.
8. Create a two-line prescription whose second medicine quantity exceeds available stock. Dispensing fails and the prescription stays Pending. The automated rollback test verifies that every stock deduction is rolled back.
9. Restart the application and check that saved branches, medicines, prescription statuses, and low-stock results reload.

## Member 4 progress - Day 3, 19 November 2026

Connected the Register Medicine form to the existing medicine registration and SQLite modules.

- Enabled the Register button and read all five form values.
- Added clear error messages for missing code or name, invalid prices, and invalid reorder levels.
- Saved valid medicines to SQLite and displayed a success message.
- Verified duplicate-code rejection and persistence after restarting the application.
- Included the required supporting modules, corrected zero-price validation, and documented setup.

The task log records the implementation commit, checks performed, and Codex assistance with examples, debugging, verification, and Git. [View Member 4's task log](member4-task-log.md)

## Member 4 progress - Day 4, 20 November 2026

- Organized the application into Register Medicine, Branches, and Receive Stock tabs.
- Connected branch creation to the existing stock module and displayed duplicate-name errors.
- Loaded saved branches and medicines into dropdowns that refresh when switching tabs.
- Connected stock receipt to the selected branch's stored ID and displayed the updated quantity.
- Verified invalid-quantity rejection, separate stock balances per branch, and persistence after restarting.

The final database check showed 15 units at Day 4 clinic and 3 units at Day 4 satellite for DAY3-001. The task log records the implementation commit and Codex assistance. [View Member 4's task log](member4-task-log.md)

## Member 4 progress - Day 5, completed 22 November 2026

- Added fictional patient, branch, prescriber, and medicine fields with a list of draft prescription lines.
- Connected prescription saving to SQLite and displayed saved records with their patient, branch, and status.
- Connected the Dispense Selected button and verified successful dispensing and rejection of a second dispense through the app.
- Corrected supporting prescription rules for patient IDs, controlled-medicine authorization during dispensing, and cancelled status, including migration of existing databases.
- Passed 16 automated tests covering authorization, ordinary medicines, multi-line rollback, repeat dispensing, persistence, and migration. Additional callback checks used mocked widgets and temporary databases.

The task log records the code contribution, checks, and Codex assistance. [View Member 4's task log](member4-task-log.md)

## Member 4 progress - Day 6, 22 November 2026

- Connected the existing LowStockView as the sixth tab and refreshed it when switching tabs.
- Verified Lake Campus MED001 appeared with quantity 3 and reorder level 5, still appeared at quantity 5, and disappeared after another receipt increased it to 6.
- Ran all 16 automated tests successfully and added the manual demo checklist above.
- Checked the application includes the modules needed for its six screens and recorded the work in the task log.

Integration fixes included correcting dropdown refresh order and indentation, adding missing draft-line controls, and upgrading prescription storage and dispensing checks. Codex assisted with examples, debugging, verification, Git, and documentation. [View Member 4's task log](member4-task-log.md)
