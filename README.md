# CSC2105 Campus Pharmacy System

This Python application manages medicines, branch stock, fictional approved prescribers, prescriptions, dispensing, and low-stock reports. It combines the five development branch histories with a shared service interface and a tkinter desktop application.

## Design, code explanation and verification

- [Implemented design and requirement traceability](docs/DESIGN.md)
- [Offline UML, database, workflow and status diagrams](docs/design-diagrams.html)
- [Current Tkinter code guide](presentation/tkinter-code-guide.html): open the HTML file in a browser to use its search, numbered source listings and transaction explanations.
- [Testing evidence and reproducible checklist](docs/TESTING.md)
- [Defects, fixes and regression outcomes](docs/DEFECTS.md)

The guide and design describe the source verified on 2 December 2026. [Verification evidence](docs/evidence/verification.json) records the tested source hashes. The [current PowerPoint slides](presentation/README.md) cover the refreshed desktop app, while the earlier 1 December deck is retained for historical comparison.

## Integrated components

| Area | Files and entry points |
| --- | --- |
| Medicine model | `medicines.py` defines abstract `Medicine`, `OrdinaryMedicine`, `ControlledMedicine`, registration, and row reconstruction. |
| Database and stock | `db.py`, `schema.sql`, and `stock.py` provide validated storage, migration, branch creation, receipt, and stock lookup. |
| Prescriptions | `prescriptions.py` creates, lists, dispenses, and cancels prescriptions and lists their medicine lines. |
| Prescriber allow-list | `db.py` seeds three approved demonstration codes; `prescriptions.py` checks current membership during controlled dispensing. |
| Desktop interface | `gui.py` defines `PharmacyApp`, with six workspaces, shared styles in `ui_theme.py`, and dispensing/cancellation controls. `low_stock_view.py` embeds the reporting frame. |
| Reports and verification | `low_stock.py` supplies the branch report. The combined suite in `tests/` includes service, database and real-widget workflow checks. |

The medicine subclasses override their type and authorization policy. Dispensing reconstructs each medicine object and calls `requires_authorized_prescriber()` polymorphically before updating stock.

## Shared service contracts

The GUI and services use the same SQLite file beside `db.py`. The initializer reads `schema.sql` from that folder and upgrades the earlier medicine-price constraint and prescription tables within one transaction.

```python
register_medicine(code, name, unit_price, reorder_level, medicine_type)
create_branch(name)
receive_stock(branch_id, medicine_code, quantity)
create_prescription(branch_id, prescriber_code, lines, patient_id="TEST-P001")
dispense_prescription(prescription_id, prescriber_code=issued_code)
cancel_prescription(prescription_id)
list_prescription_lines(prescription_id)
list_low_stock(branch_id)
```

Use keyword arguments when passing patient and prescriber identifiers. The second positional argument to `create_prescription` remains available for older callers; the current GUI saves prescriptions without a prescriber code and asks for one when dispensing controlled medicines. The entered code is checked against the current SQLite allow-list and saved with the successful dispensing transaction. Older callers that omit `patient_id` receive the documented fictional legacy identifier.

Each service also accepts keyword-only `db_path` for isolated tests. The desktop app uses the default database file. The Dispense workspace provides **Dispense selected** and **Cancel selected** actions; both require a Pending prescription. Cancellation asks for confirmation before saving.

## Run the application

Use Python 3.11 or later with tkinter installed. The application uses the Python standard library.

### Runtime dependency list

| Dependency | Purpose | Installation |
| --- | --- | --- |
| Python 3.11 or later | Application runtime; `StrEnum` requires Python 3.11+ | Install a Python distribution with Tk/Tcl support. |
| `tkinter` and `tkinter.ttk` | Desktop windows and widgets | Included with the supported Windows Python installation; a graphical display is required. |
| `sqlite3` | Persistent data and transactions | Python standard library. |
| `decimal`, `dataclasses`, `enum`, `abc`, `contextlib`, `pathlib`, `re`, `argparse` | Exact prices, domain objects, validation and initialization | Python standard library. |
| `unittest`, `unittest.mock`, `tempfile`, `concurrent.futures`, `threading` | Automated verification | Python standard library. |

No third-party Python packages or `pip install` step are required. The HTML guide and SVG diagrams also work offline. Document authoring and browser checks are outside the application's runtime dependencies.

From the project folder on Windows, initialize the schema, load fictional sample data if wanted, and start the desktop app:

```powershell
py -3.11 db.py
py -3.11 db.py --seed
py -3.11 gui.py
```

The first command creates or upgrades `pharmacy.db`; `schema.sql` must remain beside `db.py`. The seed command is optional. Starting the app also initializes the schema, so an unseeded database is a supported starting point.

Use the Medicines, Branches, Receive stock, New prescription, Dispense, and Low-stock report workspaces to complete the pharmacy workflow. Use fictional patient IDs and simulated prescriber codes. On platforms without the Windows launcher, replace `py -3.11` with the appropriate Python 3.11+ command, such as `python`.

On a fresh seeded database, Cedar Campus holds MED001 at 24 and MED002 at 12; Lake Campus holds them at 3 and 8. Re-running the seed command inserts missing samples and preserves existing balances. It does not reset a demonstration already performed.

The seed command adds three approved demonstration records to the SQLite `prescribers` table: `DR001` for `DR.CHEMO`, `DR002` for `DR.MUTAGAMBA`, and `DR003` for `DR.KIRABO WAGAGAI`. The GUI asks for a code when a controlled prescription is dispensed. It does not show a Prescribers workspace. Ordinary medicines need no code. Seeding adds missing rows without deleting other saved prescribers.

Existing compatible databases are upgraded when the application starts. Older prescription records without patient IDs receive fictional identifiers such as `FICTIONAL-LEGACY-1`. The medicine migration replaces the earlier zero-permitting price constraint with a strictly positive price constraint while preserving records and their links. If invalid legacy prices exist, setup stops for review without changing those records. Re-running initialization does not reset data.

Back up an existing database before a planned migration. The verified local upgrade on 2 December retained a backup outside the repository and preserved every record across all six tables; its non-sensitive [receipt](docs/evidence/price-migration.json) records the checks. The initialization script plus fictional seed data is sufficient to recreate a clean database; backups do not belong in the submission repository. The desktop launch command has no `--db` option; database-path injection is used by isolated tests and the transaction demonstration.

## Run tests

The tests use temporary SQLite databases.

```powershell
py -3.11 -B -m unittest discover -s tests -v
```

The combined suite covers medicine inheritance and validation, database constraints, branch stock, prescription state changes, simultaneous dispensing, low-stock thresholds, persistence, migration rollback, GUI drafts and cancellation confirmation. A fault-injection test also makes the final prescription status update fail after both stock deductions, then verifies that all deductions are rolled back and a later retry can succeed.

The [current recorded run](docs/evidence/prescriber-code-tests.txt) passed 64 tests with zero skips; its [source manifest](docs/evidence/prescriber-code-verification.json) identifies the tested files. The earlier [62-test snapshot](docs/evidence/automated-tests.txt) remains historical. See [TESTING.md](docs/TESTING.md) for coverage and ten earlier agent-operated desktop checks. Individual oral defence remains separate.

## Atomic dispensing and status transitions

`dispense_prescription()` in [prescriptions.py](prescriptions.py) owns one SQLite transaction. `BEGIN IMMEDIATE` obtains the writer reservation before checking the prescription status. It verifies the controlled-medicine policy, deducts every medicine line using the selected branch ID, updates the status from Pending to Dispensed, and calls `connection.commit()` only after all operations succeed.

Every stock deduction uses a condition requiring enough on-hand quantity. A failed check or SQL operation raises an exception. The exception handler calls `connection.rollback()` and re-raises the error for the GUI to display. The commit call is inside the protected block so a commit error also invokes rollback. The connection is always closed by `contextlib.closing`.

The transaction structure is shown below; the full validation, SQL updates and status guard are in the service function.

```python
with closing(connect(db_path)) as connection:
    try:
        connection.execute("BEGIN IMMEDIATE")
        # Check the Pending status and controlled-medicine authorisation.
        # Deduct every medicine line on this connection.
        # Update this prescription to Dispensed on this connection.
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
```

| Starting state | Action | Result | Effect on stock |
| --- | --- | --- | --- |
| Unsaved draft | Save a valid prescription | Pending | No deduction |
| Pending | Dispense successfully | Dispensed | All medicine lines deducted together |
| Pending | Dispensing fails | Pending | All tentative deductions rolled back |
| Pending | Confirm cancellation | Cancelled | No deduction |
| Dispensed or Cancelled | Try another transition | Rejected | No deduction |

Draft is an in-memory GUI state. The stored status values are Pending, Dispensed and Cancelled. Dispensed and Cancelled are terminal states in the application services. Cancellation uses its own transaction and never updates stock. The GUI enables both actions only for Pending records; the services recheck status within the transaction to protect against stale or simultaneous requests.

Run the following demonstration from the project folder. It creates a temporary database with fictional seed data, demonstrates a later-line shortage and rollback, receives enough stock for a successful commit, rejects repeat dispensing, and demonstrates Pending to Cancelled.

```powershell
py -3.11 -B demo_atomic_dispensing.py
```

The demonstration starts with MED001 at 24 and MED002 at 12. It requests 2 and 13 respectively. The failed attempt leaves both balances unchanged and status Pending. After receiving one additional MED002 unit, the successful retry commits balances of 22 and 0 with status Dispensed.

Transaction reference: [Python sqlite3 connection methods](https://docs.python.org/3.11/library/sqlite3.html#sqlite3.Connection.commit) and [SQLite transaction control](https://www.sqlite.org/lang_transaction.html).

## Group integration on 1 December 2026

The integration includes the original histories of `member1-medicine`, `member2-database`, `MEMBER-3`, `member4-tkinter`, and `member-5-lowstock` through merge commits. Integration corrections aligned the validation helpers and medicine model, preserved the GUI prescription call, normalized module/test filenames, removed duplicated prescription definitions, added the missing line-list service, and fixed ordinary dispensing.

The integration includes the reporting branch's latest low-stock service, frame, and threshold tests. Historical task logs describe their own dated snapshots and test counts.

Codex assisted with compatibility corrections, migration and concurrency checks, documentation, and integration. The member development commits retain their original authors and dates.

## Manual demo checklist

Use unused medicine codes and branch names so earlier demonstrations do not affect expected balances. The [full acceptance checklist](docs/TESTING.md#desktop-acceptance-checklist) provides fictional inputs, expected outcomes and fields for actual observations.

1. Register an ordinary medicine using an unused code and reorder level 5. Check that a zero price is rejected before saving a valid positive price.
2. Create a branch using an unused name and verify that repeating the name is rejected.
3. Receive 5 units of the new medicine at that branch. Check that quantities 0, -1, and 2.5 are rejected.
4. Open Low Stock and select the branch. The medicine appears at quantity 5. Receive 1 more unit and return to Low Stock. It is now above the threshold and disappears from the list.
5. At a branch with enough stock, create a prescription with a fictional patient ID and two medicine lines. When dispensing controlled MED002, enter `DR001` in the pop-up; check the Dispensed status.
6. Select the same Dispensed prescription again and verify that Dispense selected and Cancel selected are disabled. Run `py -3.11 -B demo_atomic_dispensing.py` to observe the service rejecting a repeated request without deducting stock.
7. Create another controlled-medicine prescription. Enter `BAD001` in the dispensing pop-up. An authorization error appears and the prescription stays Pending.
8. Create a two-line prescription whose second medicine quantity exceeds available stock. Dispensing fails and the prescription stays Pending. The automated rollback test verifies that every stock deduction is rolled back.
9. Restart the application and check that saved branches, medicines, prescription statuses, and low-stock results reload.
10. Save another Pending prescription, select Cancel selected, decline once, then confirm. Declining retains Pending; confirming saves Cancelled without stock deduction. Both action buttons are disabled for the cancelled record.

Current design diagrams, HTML explanations, migration checks and verification records were prepared with Codex assistance from the local source. They do not assign student authorship or replace individual logs. The excluded presentation slides and historical progress entries below retain their earlier snapshots.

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
