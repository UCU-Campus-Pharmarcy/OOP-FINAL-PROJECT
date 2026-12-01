## Low stock, tests, and final report

## Complete code and prerequisites

Own [low_stock.py](../low_stock.py), [low_stock_view.py](../low_stock_view.py), and [tests/test_low_stock.py](../tests/test_low_stock.py). Coordinate [README.md](../README.md), [docs/REPORT_OUTLINE.md](../docs/REPORT_OUTLINE.md), and the final test run. Each source file contains the full code for its part.

Your query needs Member 2's database helpers and schema and Member 1's medicine records. Member 4 embeds your frame and calls its `refresh()` method. Dispensing report tests also use Member 3's service. Follow the [shared interface](../docs/INTEGRATION.md).

## How the code works

`list_low_stock` validates the selected branch and queries its tracked stock rows joined to medicine records. The `<=` comparison includes quantity equal to reorder level. It also includes zero after a complete dispense. The service returns immutable `LowStockItem` records with code, name, quantity, and reorder level.

`LowStockView` is a `ttk.Frame` with its own branch selector, scrollable table, and status message. It retains a valid branch selection across refreshes and clears stale report rows before displaying a new branch. Its query runs through the service, keeping SQL separate from the widget code. A missing stock row represents an untracked item in this implementation.

Every test module creates temporary databases. Catalogue tests cover uniqueness and positive prices. Database tests cover foreign keys, repeat seeding, and independent branches. Prescription tests cover allow-list checks, rollback, duplicate lines, repeat attempts, cancellation, and concurrent dispensing. GUI tests use real Tk widgets with message boxes mocked. Your report tests cover the threshold boundary, zero, missing branch, and untracked items.

## Run and demo

```powershell
python db.py --db member5-demo.db --seed
python gui.py --db member5-demo.db
python -m unittest discover -s tests -v
```

On a fresh seeded database, choose Lake Campus on Low stock. **Expected** is `MED001` with quantity 3 and reorder level 5. Switch to Cedar Campus. **Expected** is an empty report. Receive 2 of `MED001` at Lake and refresh the report. **Expected** is MED001 at quantity 5, still included at equality. Receive one more. **Expected** is an empty report at quantity 6. Document your actual observations.

Use the [report outline](../docs/REPORT_OUTLINE.md) to collect the final UML, workflow, actual test output, defect fixes, group commits, feature-demo evidence, limitations, references, and the actual AI assistance declaration. Apply the lecturer's required formatting to the final submitted document. Keep expectations and measurements distinct.

## Suggested commits

- Implement the branch-specific low-stock service and frame.
- Cover threshold equality, zero, and branch filtering with isolated tests.
- Record the integrated test run and reproducible setup commands.
- Complete report evidence and individual contribution records.

## Task log template

| Date | My change and file | Check and actual result | Commit or evidence |
| --- | --- | --- | --- |
| [date] | [specific work] | [command or steps and observation] | [actual hash or screenshot] |

## Oral defence

1. What does the report show at the exact reorder level and at zero, and how do the tests prove branch isolation?
2. How does a second-line shortage test establish that both stored stock quantities and the prescription's pending status survived rollback?
