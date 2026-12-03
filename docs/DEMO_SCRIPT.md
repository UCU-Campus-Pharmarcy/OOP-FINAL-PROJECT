# Campus Pharmacy Demo Script

**Length:** 5–7 minutes  
**Audience:** CSC2105 OOP project demonstrators  
**Data:** Fictional only. Never enter real patient or prescriber information.

## Before the demo

Use a clean database so the seeded values and expected counts match this script.

```powershell
Remove-Item demo.db -ErrorAction SilentlyContinue
python db.py --db demo.db --seed
python gui.py --db demo.db
```

The app opens on **Medicines**. The sidebar shows `DATABASE READY`, and the footer shows the database path.

Seeded starting point:

| Item | Value |
| --- | --- |
| Registered medicines | `2` |
| Pharmacy branches | `2` (`Cedar Campus`, `Lake Campus`) |
| Pending prescriptions | `0` |
| Low-stock items | `1` (`MED001` at Lake Campus) |
| Seeded prescribers | `DR001`, `DR002`, `DR003` |

Keyboard shortcuts: `Ctrl+1` through `Ctrl+6` switch pages, `Ctrl+R` refreshes the live data.

---

## 1. Dashboard and medicine catalogue (about 60 seconds)

1. Point out the four live cards: medicines, branches, pending prescriptions, and low-stock items.
2. Stay on **Medicines** and register an ordinary medicine:
   - Medicine code: `MED-DEMO-001`
   - Medicine name: `Demo Paracetamol`
   - Unit price: `6.75`
   - Reorder level: `4`
   - Type: `Ordinary`
3. Select **Save medicine**.

Expected: the form clears, a success toast appears, `Demo Paracetamol` appears in the catalogue, and the medicine card changes to `3`.

4. Demonstrate validation with an invalid price:
   - Code: `MED-DEMO-ERR`
   - Name: `Invalid Price Demo`
   - Unit price: `-1`
   - Reorder level: `4`
5. Select **Save medicine**.

Expected: an `Invalid unit price` dialog appears and no row is added.

6. Register a controlled medicine:
   - Code: `MED-DEMO-CTRL`
   - Name: `Demo Controlled`
   - Unit price: `18.00`
   - Reorder level: `2`
   - Type: `Controlled`
7. Select **Save medicine**.

Expected: the row appears in amber and the medicine card changes to `4`.

Talking point: medicine validation and persistence stay in `medicines.py`; the GUI only collects input and calls the service.

---

## 2. Branch and branch-specific stock (about 60 seconds)

1. Open **Branches** (`Ctrl+2`).
2. Create a branch:
   - Branch name: `Demo Campus`
3. Select **Create branch**.

Expected: `Demo Campus` appears in the branch table and the branch card changes to `3`.

4. Open **Receive stock** (`Ctrl+3`).
5. Receive three receipts at `Demo Campus`:

| Receiving branch | Medicine code | Quantity | Expected result |
| --- | --- | --- | --- |
| `Demo Campus` | `MED-DEMO-001` | `20` | On hand becomes `20` |
| `Demo Campus` | `MED001` | `1` | On hand becomes `1`; row is amber (at/below reorder) |
| `Demo Campus` | `MED-DEMO-CTRL` | `10` | On hand becomes `10` |

Expected: the low-stock card changes to `2` (Demo Campus `MED001` plus Lake Campus `MED001`).

Talking point: stock belongs to a branch; the same medicine can have different balances at different branches.

---

## 3. Build and save a prescription (about 45 seconds)

1. Open **New prescription** (`Ctrl+4`).
2. Enter:
   - Fictional patient ID: `PAT-DEMO-001`
   - Branch: `Demo Campus`
3. Add a medicine line:
   - Medicine code: `MED-DEMO-001`
   - Quantity: `2`
   - Select **+ Add line**
4. Add a controlled line:
   - Medicine code: `MED-DEMO-CTRL`
   - Quantity: `1`
   - Select **+ Add line**

Expected: the draft caption shows `2 line(s) · 3 unit(s) · 1 controlled · Not saved yet`.

5. Select **Save prescription**.

Expected: the draft clears, prescription `#1` is created as `Pending`, the pending card changes to `1`, and the app switches focus to the saved record in Dispense.

Talking point: the draft is local GUI state; saving sends the complete line list to `create_prescription`, which validates and stores it atomically.

---

## 4. Controlled dispensing safeguards (about 90 seconds)

1. Open **Dispense** (`Ctrl+5`) and select prescription `#1`.
2. Point out the right-hand **Prescription detail** card: status chip, patient, branch, and the two saved lines.
3. Select **Dispense selected**.
4. When the approved-prescriber prompt appears, enter `BAD-CODE`.

Expected: a `Prescriber authorisation failed` dialog appears. Prescription `#1` stays `Pending`, and branch stock is unchanged. This demonstrates allow-list enforcement at dispensing time.

5. Select **Dispense selected** again and enter `DR001`.

Expected:
- Prescription `#1` becomes `Dispensed` (green row and green status chip).
- `MED-DEMO-001` at Demo Campus changes from `20` to `18`.
- `MED-DEMO-CTRL` at Demo Campus changes from `10` to `9`.
- The pending card returns to `0`.

Talking point: the GUI asks for a prescriber, but `prescriptions.py` performs the authorisation and all stock changes in one transaction.

---

## 5. Oversell rejection and cancellation (about 60 seconds)

1. Return to **New prescription** (`Ctrl+4`).
2. Enter:
   - Fictional patient ID: `PAT-DEMO-002`
   - Branch: `Demo Campus`
   - Medicine: `MED001`
   - Quantity: `100`
3. Select **+ Add line**, then **Save prescription**.

Expected: prescription `#2` is saved as `Pending`; the pending card changes to `1`.

4. Open **Dispense** (`Ctrl+5`), select prescription `#2`, and select **Dispense selected**.

Expected: an insufficient-stock error appears. Prescription `#2` stays `Pending`, and all stock values are unchanged. This demonstrates rollback across the whole prescription.

5. With prescription `#2` still selected, choose **Cancel selected** and confirm.

Expected: prescription `#2` becomes `Cancelled`, the pending card returns to `0`, and no stock is deducted.

Talking point: only pending prescriptions can change status; dispensed and cancelled records are protected by service-level checks.

---

## 6. Low-stock report (about 45 seconds)

1. Open **Low-stock report** (`Ctrl+6`).
2. Select `Demo Campus` in the branch selector.

Expected: one row for `MED001` with on hand `1` and reorder level `5`. The amber chip shows `1 at reorder level`, and the red chip shows `0 out of stock`.

3. Select `Lake Campus`.

Expected: one row for `MED001` with on hand `3` and reorder level `5`.

Talking point: `low_stock.py` returns only tracked medicines at or below their reorder level for the selected branch; the GUI does not run SQL.

---

## 7. Closing summary (about 20 seconds)

Summarise the design:

- Services own validation, SQL, authorisation, and transactions.
- The GUI owns widget composition, selection, and user feedback.
- The four live cards, toast messages, coloured rows, status chips, and empty states make system state easy to read.
- Rejections are demonstrated without corrupting stock or saved records.
- Use `python -m unittest discover -s tests -v` to show the 64-test suite passing.
