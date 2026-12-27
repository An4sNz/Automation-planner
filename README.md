# Automation Planner

A browser-based decision-support tool for prioritizing business process automation, modeling financial outcomes, and planning implementation. Built for business analysts, digital transformation teams, and students.

**[Open the live demo](https://an4snz.github.io/Automation-planner/automation-planner.html)** (published from the main branch).

> Starting data is illustrative. The outputs are modeled estimates, not measured results or guaranteed financial savings. All currency inputs and outputs use USD.

![Original interface screenshot](automation-planner.png)

## Features

- Score business processes by value, feasibility, and risk; edit, sort, add, remove, or select pilots.
- Model capacity saved, gross and net annual benefit, upfront investment, payback, three-year ROI, and monthly cumulative cash position.
- Compare nine assumptions scenarios with automation share ±10 percentage points and hourly cost ±20%.
- Save and restore named scenarios locally in the browser.
- Export an Excel-compatible CSV containing assumptions, process inventory, ROI, cash flow, and sensitivity results; print the report or use the browser's Save as PDF option.
- Follow a 26-week implementation roadmap and view an automatically ranked pilot shortlist.

## Quick start

1. Clone or download this repository.
2. Open `automation-planner.html` with a modern browser. Keep `planner-model.js` beside the HTML file.
3. Enter your assumptions, score processes and select pilots. Use the ROI and Roadmap tabs to interpret the results.

For reliable saved scenarios, serve the folder locally (no third-party dependencies required):

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000/automation-planner.html. No backend, credentials, or API keys are required.

## Calculation methodology

```
priority = (value×w1 + feasibility×w2 + (6−risk)×w3) / (w1+w2+w3) / 5 × 100
monthly hours saved = selected monthly hours × automation share
gross annual benefit = monthly hours saved × 12 × loaded hourly cost
one-time investment = selected build costs + training
net annual benefit = gross annual benefit − yearly licences and maintenance
payback (months) = investment / (net annual benefit / 12)
three-year ROI (%) = (3 × gross annual benefit − total three-year cost)
                     / total three-year cost × 100
total three-year cost = investment + 3 × annual licences and maintenance
```

If no pilot is selected, costs and benefits are zero. No payback is shown when net benefit is non-positive. ROI is undefined when total cost is zero. Zero combined scoring weights produce zero priority. Inputs are bounded to their allowed ranges.

## Assumptions and limitations

- Savings begin in month 1 after go-live, with no ramp-up period, discounting, tax, or financing.
- The same automation share applies to every selected process. Capacity saved will not necessarily become cash savings.
- Scores are subjective; validate the assumptions against real baselines, organizational constraints, and pilot results.
- Saved scenarios are local to the browser and are not encrypted or synchronized. Do not store confidential process data on shared devices. Export a copy if needed.
- CSV works with spreadsheet applications; it is not a native XLSX workbook. PDF export uses the browser's print dialog.
- The screenshot shows the earlier interface; use the app itself for current features.

## Development and quality

The UI is plain HTML/CSS/JavaScript. `planner-model.js` holds the pure calculation, input-normalization, sensitivity, and CSV functions. Run tests with Node.js 22 or later:

```bash
node --test tests/model.test.js
```

Before opening a pull request, also check add/remove, scenario save/load, tabs, export, keyboard navigation and mobile layout manually in a modern browser.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). Issues and well-scoped pull requests are welcome, especially for accessibility, reproducible test cases, and validated business modeling improvements.

The project is at an early stage. No claims about customer adoption or measured financial impact are made. See [IMPACT.md](IMPACT.md) for how impact can be documented responsibly.

## License and author

[MIT](LICENSE) © 2026 Anas Alqahtani.

Created by Anas Alqahtani, MIS student at King Saud University.

an4salgahtani@gmail.com | [LinkedIn](https://www.linkedin.com/in/anasmalqahtani)
