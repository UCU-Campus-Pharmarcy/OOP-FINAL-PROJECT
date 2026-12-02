# Campus Pharmacy: requirements and implemented design

Prepared with Codex assistance on 2 December 2026 from the current local project files. This is the Milestone One design package for the implemented application. It describes the working files, including local changes awaiting review; it does not claim that those changes are already committed, submitted or deployed.

## 1. Problem, users and scope

A campus pharmacy needs one medicine catalogue shared by several dispensing branches. A medicine can have different quantities at different branches. Staff need to register medicines, receive stock at a chosen branch, record prescriptions for fictional patients, dispense all requested medicines together, and identify stock requiring replenishment.

The principal integrity problem is partial dispensing. If a prescription has several lines and a later line fails, saving an earlier deduction would leave both inventory and prescription status misleading. The design therefore places every deduction and the final status change in one SQLite transaction.

The application supports a pharmacy operator using six desktop workspaces. An approved fictional prescriber is represented by an allow-list record, rather than a separate logged-in user. Ordinary and controlled medicines share catalogue data; controlled dispensing applies an additional authorization policy. Cancellation of a Pending prescription is included as an extension and never deducts stock.

The scope covers medicine registration and listing, branch creation, stock receipt and lookup, multi-line prescription creation, dispensing, cancellation, low-stock reporting, persistence, fictional seeds and compatible database initialization. It does not model a separate Patient class or patient table. `patient_id` is a required nonblank fictional identifier. The project does not prescribe a currency, so prices use exact two-decimal values without inventing a currency label.

## 2. Diagram set

Open the [offline diagram viewer](design-diagrams.html) for readable diagrams with fit/zoom controls. Each SVG is a vector export that can also be opened directly or inserted into the report. Editable Mermaid sources accompany the exports. No network connection or added application dependency is required.

| ID | Diagram | Rendered export | Editable source |
| --- | --- | --- | --- |
| D1 | Domain classes and persisted associations | [Domain class model](diagrams/class-domain.svg) | [Mermaid](diagrams/class-domain.mmd) |
| D2 | Interface classes and service dependencies | [Interface and services](diagrams/class-interface.svg) | [Mermaid](diagrams/class-interface.mmd) |
| D3 | SQLite entities, keys and multiplicities | [Entity relationship model](diagrams/database-er.svg) | [Mermaid](diagrams/database-er.mmd) |
| D4 | Operator workflow, commit and rollback | [Workflow](diagrams/workflow.svg) | [Mermaid](diagrams/workflow.mmd) |
| D5 | Draft and prescription status transitions | [State model](diagrams/states.svg) | [Mermaid](diagrams/states.mmd) |

![D1: domain classes and persisted associations](diagrams/class-domain.svg)

![D2: interface classes and service dependencies](diagrams/class-interface.svg)

![D3: database entities and keys](diagrams/database-er.svg)

![D4: operator workflow and transaction outcomes](diagrams/workflow.svg)

![D5: prescription state transitions](diagrams/states.svg)

The two class views together include all 13 application/domain classes. Framework types are labelled as external. Service boxes are modules containing functions, not invented service classes. Dashed key associations describe stored relationships or branch-scoped query results; they do not imply that the Python records contain object collections.

## 3. Functional requirements

| ID | Required behavior and acceptance condition |
| --- | --- |
| FR01 | Register and list medicines. Normalize a nonblank code; reject duplicate codes and blank names; accept only a positive price with at most two decimal places and a nonnegative integer reorder level. Reload the correct ordinary or controlled subtype. |
| FR02 | Represent ordinary and controlled medicines with a common abstract type and different authorization behavior. Dispensing must call the same policy method on reconstructed medicine objects. |
| FR03 | Create and list branches with stable IDs and nonblank, case-insensitively unique names. A dropdown's display order must not substitute for its stored ID. |
| FR04 | Receive a positive integer quantity into one existing branch/medicine pair. Return the new total, preserve other branches and reject a total exceeding SQLite's integer limit. |
| FR05 | Build an in-memory prescription draft containing medicine/positive-integer-quantity pairs. Permit removing a selected draft line; a failed save must retain the draft. |
| FR06 | Save a Pending prescription with an existing branch, nonblank fictional patient ID and at least one valid medicine line. Aggregate repeated normalized medicine codes. Saving the header and all lines succeeds together without deducting stock. |
| FR07 | Require a currently allow-listed prescriber when any requested medicine's policy requires it. A blank or unlisted code is permitted for ordinary medicines and may be saved before controlled authorization is checked at dispensing. |
| FR08 | Dispense a Pending prescription at its selected branch. All guarded stock deductions and the Pending-to-Dispensed update must commit together. Any failed check, line update, status update or commit must enter rollback handling. |
| FR09 | Reject repeat dispensing and transitions from Dispensed or Cancelled. Simultaneous requests must not deduct a prescription twice. |
| FR10 | Cancel only a Pending prescription. Ask for confirmation in the desktop app. Confirmed cancellation commits Cancelled without changing stock; declining confirmation changes nothing. |
| FR11 | Report tracked medicines at the chosen branch when `quantity <= reorder_level`, including equality and zero. Exclude above-threshold rows, other branches and untracked medicine/branch pairs. |
| FR12 | Present Medicines, Branches, Receive stock, New prescription, Dispense and Low-stock report workspaces. Show clear validation/error feedback and refresh records/selections after actions or navigation. |
| FR13 | Persist saved catalogue, branches, balances, prescriptions and statuses across reopening. Initialize missing tables and support existing compatible records without resetting balances. Fictional seeding inserts missing sample records without replenishing existing stock. |

## 4. Nonfunctional requirements and design responses

These are design requirements and verification targets. Test names in section 10 identify evidence; this document does not invent execution results or response-time measurements.

| ID | Requirement | Implemented response / verification boundary |
| --- | --- | --- |
| NFR01 | Integrity across failures and competing writers | Explicit dispensing transaction; writer reservation before status reads; guarded quantities and status update; rollback handling; foreign-key and storage checks. Verify late failure and concurrent requests with temporary databases. |
| NFR02 | Exact, bounded numeric data | `Decimal` parsing and integer minor units; strict Python integer validators reject booleans and fractions; maximum `2**63 - 1`; SQLite checks independently protect stored types and lower bounds. |
| NFR03 | Persistence and safe initialization | A file-backed SQLite database; initialization and migration in a transaction; repeated seed/setup should preserve existing user data. Run migration and reopening tests against isolated files. |
| NFR04 | Maintainability and separation of responsibilities | `PharmacyApp` owns interface state, `LowStockView` owns its report widgets, service modules enforce business rules, and `db.py` owns shared connections/setup/validation. Domain records are frozen. |
| NFR05 | Clear operation and recoverable input errors | Read-only selectors, contextual messages, empty states, disabled terminal-state actions, retained failed drafts, stable row IDs and explicit refresh paths. Real-widget tests exercise these behaviors. No unmeasured usability score is asserted. |
| NFR06 | Reproducibility with limited dependencies | Python 3.11+ standard-library application with Tkinter/Tcl available. Services accept keyword-only `db_path` for isolated tests. The GUI launches with `python gui.py`; `gui.py` has no `--db` command-line option. |
| NFR07 | Safe module import and test isolation | `main()` is guarded by `if __name__ == "__main__"`; importing `gui` must not create a Tk window or open the default database. Tests pass a separate path to `PharmacyApp(root, db_path=...)`. |

## 5. Implemented Python class model

Source files are [medicines.py](../medicines.py), [stock.py](../stock.py), [prescriptions.py](../prescriptions.py), [low_stock.py](../low_stock.py), [gui.py](../gui.py), [low_stock_view.py](../low_stock_view.py) and [db.py](../db.py). D1 and D2 show the model. Constructors and generated dataclass methods are omitted from diagram method compartments unless they contain important custom behavior.

| Class | Attributes / properties | Behavior and responsibility |
| --- | --- | --- |
| `MedicineType(StrEnum)` | `ORDINARY = "Ordinary"`, `CONTROLLED = "Controlled"` | String-compatible discriminator used by properties and persistence. |
| `Medicine(ABC)` | Frozen `code: str`, `name: str`, `unit_price_minor: int`, `reorder_level: int`; read-only `unit_price: Decimal`; abstract `medicine_type: MedicineType` | `__post_init__()` normalizes/validates construction. `requires_authorized_prescriber()` returns `False` by default. The abstract property prevents direct construction of an incomplete base object. |
| `OrdinaryMedicine(Medicine)` | Inherits the four fields; `medicine_type` returns `ORDINARY` | Inherits the default authorization policy. |
| `ControlledMedicine(Medicine)` | Inherits the four fields; `medicine_type` returns `CONTROLLED` | Overrides `requires_authorized_prescriber()` to return `True`. |
| `Branch` | Frozen `id: int`, `name: str` | Read-only result of validated branch creation/listing. |
| `StockItem` | Frozen `medicine_code: str`, `name: str`, `quantity: int`, `reorder_level: int` | Branch-scoped inventory query result. The branch is supplied to `list_stock`; it is not an additional field on each result. |
| `Prescriber` | Frozen `code: str`, `name: str` | Read-only fictional allow-list record returned by `list_prescribers()`. |
| `Prescription` | Frozen `id: int`, `branch_id: int`, `prescriber_code: str | None`, `status: str`, `patient_id: str` (legacy default `FICTIONAL-LEGACY`) | Header returned by `list_prescriptions()`. State changes occur in services/database transactions, not by mutating the result object. |
| `PrescriptionLine` | Frozen `medicine_code: str`, `quantity: int` | Line result scoped by `list_prescription_lines(prescription_id)`. Its owning ID is held by the persisted row/query context rather than a field on this result record. |
| `LowStockItem` | Frozen `medicine_code: str`, `name: str`, `quantity: int`, `reorder_level: int` | Independent report projection returned by the filtered SQL query. It is not a subclass of `StockItem`. |
| `PharmacyApp` | `root`, `db_path`, `draft_lines`, `branch_ids`, cached medicines/branches/prescriptions, `pages`, `nav_buttons`, `current_page`, widget references and Tk variables | An ordinary Python class owning the workspace state. Receives a `tk.Tk` root; it does **not** inherit `tk.Tk`. Builds the shell/forms, maps IDs, validates text inputs, calls services and refreshes feedback/views. Creates one `LowStockView`. |
| `LowStockView(ttk.Frame)` | `db_path`, `branch_ids`, selector/report widgets, row count/status variables and empty-state labels | `__init__`, `_resize_text`, `_show_empty`, `refresh`, `_clear_report`, `_load_report`. Loads branches and low-stock rows through services, preserves a valid selection and handles empty/error states. |
| `PharmacyError(ValueError)` | No additional instance fields | Shared domain/input failure type; callbacks can catch it through `ValueError`. Unexpected SQLite failures have separate UI messages. |

Only `Medicine` implements custom constructor validation. The other frozen records package results from validated services/queries; freezing alone does not validate manually constructed records. The GUI's mutable draft is an instance list, separate from immutable saved-result records.

### PharmacyApp method groups

| Responsibility | Implemented methods |
| --- | --- |
| Construction and reusable controls | `__init__`, `_build_shell`, `_card`, `_page`, `_field`, `_table`, `_replace_rows` |
| Screen construction | `_build_medicines`, `_build_branches`, `_build_stock`, `_build_prescription`, `_build_dispense` |
| Navigation, layout and feedback | `show_page`, `_adapt_layout`, `_notify`, `_error` |
| Refresh and display | `_set_choices`, `refresh_all`, `refresh_stock_choices`, `_render_medicines`, `_render_stock`, `_update_medicine_hint`, `clear_medicine_form`, `_render_draft`, `refresh_prescriptions`, `_update_dispense_selection` |
| User actions | `handle_register`, `handle_create_branch`, `handle_receive_stock`, `handle_add_line`, `handle_remove_line`, `handle_save_prescription`, `handle_dispense`, `handle_cancel_prescription` |

`main()` creates the root, constructs `PharmacyApp(root)` and runs `root.mainloop()`. Buttons pass bound methods such as `command=self.handle_save_prescription`. Navigation calls `show_page()` and then `refresh_all()`. The current implementation uses sidebar navigation and stacked frames, rather than notebook tab events.

### OOP choices actually exercised

* **Abstraction:** `Medicine` declares an abstract category property shared by its concrete subtypes.
* **Inheritance/overriding:** the subtypes inherit fields; both supply category properties and the controlled subtype overrides authorization behavior. `LowStockView` extends a framework frame.
* **Encapsulation:** medicine invariants are checked at construction; read-only properties/frozen fields protect normal attribute assignment. `PharmacyApp` groups its mutable UI state under `self` and delegates business writes to service functions. Underscored helper names express intended internal use rather than enforced access security.
* **Polymorphism:** `medicine_from_row()` rebuilds the correct subtype. `dispense_prescription()` calls `requires_authorized_prescriber()` on each object through the common interface. It does not ask the GUI to implement subtype-specific rules.
* **Composition and dependency:** `PharmacyApp` creates/contains one report frame. It uses the supplied root and service functions. Python query records carry IDs; SQLite foreign keys implement the persisted relationships.

## 6. SQLite entity outline and relationships

The canonical definition is [schema.sql](../schema.sql). D3 separates persisted entities from Python projections.

| Table | Key and fields | Constraints / relationships |
| --- | --- | --- |
| `medicines` | PK `code`; `name`, `unit_price_minor`, `reorder_level`, `medicine_type` | Nonblank code/name, positive integer minor-unit price, nonnegative integer reorder level, category restricted to Ordinary/Controlled. |
| `branches` | PK `id`; `name` | Nonblank name, `UNIQUE COLLATE NOCASE`. |
| `stock` | Composite PK `(branch_id, medicine_code)`; `quantity` | FKs to branches/medicines; stored quantity is a nonnegative integer. Each row represents one tracked pair. |
| `prescribers` | PK `code`; `name` | Nonblank fictional code/name. The service checks membership only when required by a medicine policy. |
| `prescriptions` | PK `id`; FK `branch_id`; `patient_id`, nullable `prescriber_code`, `status` | Nonblank patient text; a supplied prescriber string must be nonblank; status restricted to Pending/Dispensed/Cancelled. `prescriber_code` deliberately has no unconditional FK. |
| `prescription_lines` | Composite PK `(prescription_id, medicine_code)`; `quantity` | FKs to prescription/medicine; positive integer quantity; one stored line per medicine per prescription after aggregation. |

Multiplicity is one branch to zero or many stock rows and prescriptions; one medicine to zero or many stock rows and prescription lines; one saved prescription to one or many lines **through the creation service**. A line belongs to exactly one prescription and references exactly one medicine. The foreign keys alone do not enforce “at least one line”; creation and dispensing validate it in the application.

An ordinary prescription can contain a blank or unlisted prescriber code. Consequently, a mandatory foreign key to the allow-list would enforce the wrong rule. Controlled dispensing checks the current table on the same transaction connection; a removed/unlisted code cannot authorize it. D3 marks this as a conditional application check, not a database FK.

Prices are stored as integer minor units and exposed as `Decimal`; no float conversion is required. `stock` is an association entity, not a missing Python `Stock` class. `StockItem` and `LowStockItem` add medicine names/reorder levels from joins for display.

## 7. Invariants and enforcement

| ID | Invariant | Enforcement |
| --- | --- | --- |
| I01 | Medicine code is trimmed/uppercased, nonblank and unique; name is nonblank. | Shared normalization, medicine construction/registration, PK and CHECK constraints. |
| I02 | Price is strictly positive with up to two decimal places at input; reorder level is a bounded nonnegative integer. | Exact price parser, constructor/shared validators, SQLite integer/CHECK constraints. |
| I03 | Stored quantities cannot be negative; receipt and line quantities must be positive bounded integers, excluding booleans/fractions. | Shared validators, guarded updates and database checks. |
| I04 | A branch/medicine pair identifies exactly one stock balance. A different branch cannot satisfy a prescription. | Composite key and every stock read/update using both identifiers. |
| I05 | A saved prescription has one valid branch, required patient text and at least one valid medicine line. | Creation transaction validates existing records and saves header/lines together; dispensing rechecks that lines exist. |
| I06 | Only Pending can become Dispensed or Cancelled. Both target statuses are terminal for the provided services. | Writer reservation, status lookup, guarded status UPDATE and affected-row check. UI disabling is additional feedback, not the sole guard. |
| I07 | A controlled dispense needs current allow-list membership; ordinary dispensing does not. | Reconstructed medicine objects and polymorphic policy, followed by conditional allow-list query. |
| I08 | Stock and Dispensed status form one all-or-nothing change. | One connection/transaction, explicit `commit()` after all writes, explicit `rollback()` in the exception handler. |
| I09 | Low stock includes tracked equality/zero rows and excludes other branches/untracked pairs/above-threshold rows. | SQL joins with selected branch and `quantity <= reorder_level`. |
| I10 | Failed drafts and declined cancellation do not change saved inventory/status. | GUI retains failed drafts; cancellation confirmation precedes the service call; cancellation never updates stock. |

## 8. Screens and operator workflow

| Workspace key / visible name | Inputs and actions | Domain/service boundary and result |
| --- | --- | --- |
| `medicines` / Medicines | Code/name, price/reorder level, Ordinary/Controlled radio choices; Save medicine, Clear and catalogue search | `register_medicine`, `list_medicines`; validation feedback and refreshed catalogue. |
| `branches` / Branches | Branch name; Create branch; view saved IDs/names | `create_branch`, `list_branches`; unique saved branch and refreshed choices. |
| `stock` / Receive stock | Branch, medicine, quantity; Receive stock; view branch inventory | `receive_stock`, `list_stock`; updated selected-branch total and highlighted low rows. |
| `prescription` / New prescription | Fictional patient, branch, optional prescriber, medicine/quantity; Add line, Remove line, Save prescription | Draft remains in `self.draft_lines`; `create_prescription(..., patient_id=..., db_path=...)` saves Pending and leaves stock intact. |
| `dispense` / Dispense | Select saved record; Refresh; Dispense selected or Cancel selected | `list_prescriptions`, `dispense_prescription`, `cancel_prescription`; actions enabled for Pending, confirmation for cancel, refreshed saved status. |
| `reports` / Low-stock report | Branch selector and Refresh report | `LowStockView` calls `list_branches` and `list_low_stock`; branch-specific report, count and empty/error states. |

D4 shows the workflow. Creating catalogue/branch data precedes using those records; stock receipt precedes successful dispensing. A prescription can be saved before sufficient stock or controlled authorization exists. Replenishing stock can allow a failed Pending prescription to be retried.

### Atomic dispensing sequence

1. Validate the supplied prescription ID, open one connection and execute `BEGIN IMMEDIATE` before reading status. SQLite serializes competing writers; another request must recheck state after obtaining its reservation.
2. Read the header, require Pending and read nonempty lines joined to medicines.
3. Reconstruct the subtype of every medicine. If any policy requires authorization, verify the current simulated prescriber allow-list on this connection.
4. Deduct each medicine using the selected branch ID, code and `quantity >= requested` condition. These are tentative writes. A missing/short row raises a domain failure.
5. Update the same header with `WHERE id = ? AND status = 'Pending'`; require one changed row. Call `connection.commit()` only after all line and status writes succeed.
6. The `except BaseException` handler calls `connection.rollback()` and re-raises. This covers later-line and status-update failures and includes a commit error in the protected region. The connection is closed when control leaves the service. The GUI reports success only after the service returns.

Stock receipt and prescription creation use their own connection transactions. Cancellation reserves the writer, rechecks Pending, changes only status and explicitly commits or rolls back. The GUI calls services synchronously, so it regains event processing when each call returns.

### Status model

| Starting state | Action / outcome | Next state | Stock effect |
| --- | --- | --- | --- |
| Unsaved draft (memory only) | Valid save | Pending | None |
| Unsaved draft | Validation/save failure | Unsaved draft retained | None |
| Pending | Successful dispense transaction | Dispensed | Every line deducted together |
| Pending | Dispense rejection or failed write | Pending after rollback | No deduction committed |
| Pending | Confirm cancellation | Cancelled | None |
| Pending | Decline cancellation | Pending | None |
| Dispensed or Cancelled | Attempt dispense/cancel | Existing state; rejected | None |

Only Pending, Dispensed and Cancelled are stored status values. D5 shows these transitions and distinguishes the in-memory draft from persisted records.

## 9. Initialization, storage and source boundaries

`DB_PATH` points beside `db.py` to `pharmacy.db`, and `SCHEMA_PATH` points to `schema.sql`. `connect()` enables foreign-key checks and uses `sqlite3.Row`. SQL values use parameters. `initialize_database()` creates missing tables and upgrades supported legacy schemas in one transaction, checks foreign-key consistency before successful completion, and restores connection checking afterward.

Legacy prescription headers are rebuilt when needed to support required fictional patient IDs, nullable prescriber text and the three statuses while retaining their IDs/lines and supported data. `_migrate_medicines()` upgrades the earlier nonnegative-price table to the canonical strictly-positive-price schema. It preserves row IDs, codes, fields and explicit indexes/triggers, leaving stock and prescription links intact. Invalid legacy prices cause setup to fail and roll back; initialization does not silently correct prices or drop records. A failure after a tentative table rebuild also restores the original schema and records. The [testing evidence](TESTING.md) and [price migration receipt](evidence/price-migration.json) record the performed checks separately from these design rules.

The desktop entry point is `python gui.py`. The database setup CLI separately supports `python db.py --seed` and `python db.py --db PATH --seed`. Selecting a custom path for the GUI is a programmatic constructor/service option used by tests; it is not a GUI command-line flag. `ui_theme.py` supplies shared widget styles. The offline diagrams add no application runtime dependency.

## 10. Requirements-to-implementation-to-test traceability

The identifiers below point to actual test methods, not proposed filenames or invented passing results. Run the group's final checks on the reviewed working tree and retain the real output separately. GUI tests require Tkinter and a usable display and may be skipped when that environment is unavailable.

Test source abbreviations: [M = test_medicines.py](../tests/test_medicines.py), [D = test_database.py](../tests/test_database.py), [P = test_prescriptions.py](../tests/test_prescriptions.py), [W = test_pharmacy.py](../tests/test_pharmacy.py), [L = test_low_stock.py](../tests/test_low_stock.py), [G = test_gui.py](../tests/test_gui.py).

| Requirement | Class/service and workspace | Actual verification method(s) | Design evidence |
| --- | --- | --- | --- |
| FR01, I01–I02 | `Medicine`, `register_medicine`, Medicines | M: `test_register_normalizes_and_reloads_exact_price`; `test_duplicate_code_preserves_original`; `test_invalid_prices_save_no_records`; `test_fields_and_reorder_level_are_validated` | D1, D3; sections 5–7 |
| FR02, NFR04 | Concrete medicine subtypes, `medicine_from_row`, dispensing | M: `test_loaded_subclasses_have_distinct_polymorphic_policy`; `test_constructor_enforces_invariants_and_objects_are_read_only` | D1; OOP choices |
| FR03, I04 | `Branch`, `create_branch`, `PharmacyApp.branch_ids`, Branches/Receive stock | D: `test_branch_names_are_trimmed_unique_and_case_insensitive`; G: `test_registration_and_receipts_use_actual_branch_ids` | D1–D3; screen map |
| FR04, I03–I04 | `receive_stock`, `StockItem`, Receive stock | D: `test_receipts_are_branch_specific_and_survive_reopen`; `test_receipt_rejects_invalid_amounts_without_changing_stock`; `test_stock_total_limit_is_exact_and_overflow_is_atomic` | D3–D4; invariants |
| FR05, I10 | `PharmacyApp.draft_lines`, add/remove/save methods, New prescription | G: `test_remove_line_and_failed_save_preserve_the_remaining_draft` | D2, D4–D5 |
| FR06, I05 | `Prescription`, `PrescriptionLine`, `create_prescription`, New prescription | P: `test_duplicate_codes_are_aggregated_before_saving`; `test_invalid_lines_create_no_prescription`; W: `test_patient_identifier_is_required_when_supplied_and_survives_reconnect` | D1, D3–D5 |
| FR07, I07 | Medicine policy and `dispense_prescription`, Dispense | W: `test_ordinary_prescriptions_allow_blank_and_unapproved_prescribers`; `test_controlled_prescriptions_check_allow_list_at_dispense`; `test_removed_prescriber_cannot_authorize_a_pending_controlled_prescription` | D1, D3–D4 |
| FR08, I08, NFR01 | `dispense_prescription`, Dispense | P: `test_second_line_failure_rolls_back_and_retry_can_succeed`; `test_status_update_failure_rolls_back_stock_and_allows_retry`; G: `test_dispense_failures_keep_all_stock_and_pending_status` | D4–D5; atomic sequence |
| FR09, I06, NFR01 | Guarded status change and writer reservation, Dispense | P: `test_concurrent_dispense_reduces_stock_only_once`; W: `test_repeat_dispense_leaves_stock_unchanged`; P: `test_cancelled_prescription_rejects_dispense_and_repeat_cancellation` | D4–D5 |
| FR10, I06, I10 | `cancel_prescription`, `handle_cancel_prescription`, Dispense | G: `test_confirmed_cancellation_changes_pending_status_without_stock_changes`; `test_declining_cancellation_preserves_pending_status_and_stock`; `test_dispensed_prescription_cannot_be_cancelled_through_the_callback` | D2, D4–D5 |
| FR11, I09 | `LowStockItem`, `list_low_stock`, `LowStockView`, Low-stock report | L: `test_threshold_is_inclusive_and_one_above_is_excluded`; `test_zero_after_dispensing_is_reported_at_zero_reorder_level`; `test_untracked_items_and_other_branch_rows_are_excluded` | D1–D4 |
| FR12, NFR05 | `PharmacyApp`, `LowStockView`, six workspaces | G: `test_empty_screens_and_stale_choices_are_safe`; `test_two_line_save_and_dispense_refresh_the_saved_record`; manual screen-map review | D2, D4; screen map |
| FR13, NFR03 | `initialize_database`, seeding and connections | D: `test_reinitialization_and_seed_preserve_existing_balances`; W: `test_migration_preserves_ids_lines_statuses_and_other_records`; `test_failed_initialization_rolls_back_legacy_schema_and_all_data` | D3; initialization boundaries |
| FR13, I02, NFR03 | `_migrate_medicines`, canonical price CHECK, initializer | D: `test_upgrade_preserves_all_records_and_rejects_zero_at_sqlite_layer`; `test_repeated_upgrade_preserves_schema_and_records`; `test_invalid_legacy_price_stops_upgrade_without_changing_schema_or_records`; `test_failure_after_rebuild_rolls_back_the_original_table_and_all_records` | D3; initialization boundaries; migration receipt |
| NFR02 | Shared validators, constructor, receipt guards and SQLite checks | M: `test_price_database_limit_is_exact`; D: `test_sqlite_independently_rejects_invalid_medicine_values`; `test_sqlite_rejects_negative_or_fractional_stock`; `test_stock_total_limit_is_exact_and_overflow_is_atomic` | D1, D3; I02–I03 |
| NFR06–NFR07 | Guarded `main`, standard-library modules, constructor path injection | G: `test_import_does_not_open_a_window_or_database`; isolated setup in test modules; manual environment/setup check | D2; source boundaries |

## 11. Review and use of this package

The class and entity views describe the implementation rather than adding missing domain/service classes for appearance. Use the screen map, invariants and traceability table when defending why a control exists and which layer enforces a rule. Confirm that the final working files, rendered diagrams and recorded test output still agree after any later change. See [TESTING.md](TESTING.md) for the measured verification run and [DEFECTS.md](DEFECTS.md) for fixes and remaining limitations. The [verification record](evidence/verification.json), [test output](evidence/automated-tests.txt) and [transaction demonstration output](evidence/atomic-dispensing-demo.txt) provide the separate recorded evidence.

This design package supports the requirements/design milestone. The separately required final report, its prescribed formatting, individual contribution records and the timed group demonstration remain distinct submission items. Preparing this package does not claim those other items have been completed.
