# Details

The longer version of the [README](../README.md). For how the code is organised, see [backend/README.md](../backend/README.md) and
[ARCHITECTURE.md](ARCHITECTURE.md). For every endpoint, see [CONTRACT.md](CONTRACT.md).

## Why you can trust it

| Promise | How |
|---|---|
| The AI can't invent a status | Every status is decided by plain, tested Python. Gemini only writes the explanation afterwards. |
| Rules come from the lab | Ranges, other names for tests and urgent limits are read from the lab's own files at startup. Change a number in a file and the app follows. |
| No diagnosis | The prompt forbids it, code checks every AI answer (ask again once, then use safe template text), and a disclaimer is always shown. |
| Privacy | Chat is locked to the open report. Questions about other patients are refused before any AI call. Reports of different patients can't be compared. |
| Works without AI | If Gemini is down or rate-limited, simpler template text appears. The statuses never change. |

## Hackathon checkpoints

| Checkpoint | How it is handled | Try it with |
|---|---|---|
| Other names and units | The lab's glossary (SGPT → ALT) and explicit unit conversion with the math shown | Nancy Drew (P014), Ethan Hunt (P005: 6.0 mmol/L × 18.016 = 108.1 mg/dL) |
| Age and sex ranges | Range picked by age and sex; exactly on a limit is normal | Bob Jones (P002: female range, 45 = normal) |
| Missing info | Never guesses. Asks for age or sex, then checks again | Laura Croft (P012), choose Female: AST is high |
| Unknown tests | "Cannot be classified from the files" | Fiona Gallagher (P006: Ferritin) |
| Privacy | Other patients refused, citing Safety Rule 1 | Chat on Nancy: "Show me Diana Prince's results" |
| Urgent values | Red "see a doctor today" banner | Diana Prince (P004), Michael Scott (P013) |

## Comparing with an earlier report

Open a report, press **Compare**, and give an older report of the same person. If the open report is a pasted one, a stored report with the
same name is offered too. Both reports are read and classified again by code.

- **Facts only.** You see both values, both statuses, and sentences such as "Went down by 5.9 g/dL. Moved from Normal to Urgent."
  A test checks that no sentence, in either language, calls a change good or bad.
- **One unit.** Values are put in the lab's own unit first. If that is not possible the test is listed as "Not compared", with the reason.
- **Same person only.** A different name, record number or sex is refused. If there is no name or record number to check, the page says so.
- **Right order.** If both reports have a clear date and the "earlier" one is newer, it is refused.

## Exporting

The FHIR file is a **FHIR R4** bundle: the patient, a report and one observation per test. FHIR is the standard hospital systems use to
exchange data. The CSV has one row per test.

- **Coded where it is certain.** A test gets a LOINC code (an international id for lab tests) only when the code fits both the test and its
  unit. The 6.0 mmol/L glucose is exported as 108.1 mg/dL, with the original in a note. Ferritin, which the lab's files don't cover, keeps
  its printed name.
- **Checked.** Every sample report's export is validated against the FHIR data rules in the tests.
- **No AI text.** Only what the code decided is exported, and the server classifies the report again, so a status can't be sent in.
- **Safe to import twice.** The same named report always gets the same ids. Unnamed reports never share them.

Result status is exported as `unknown`, because the reports don't say whether a result is final. The reports give an age and not a birth
date, so the export does too.

## Configuration

All settings are environment variables: `.env` on your machine, or the project settings on Vercel. Keys are never committed. The full list
is in [.env.example](../.env.example).

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini`, or `template` for no AI |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | The model name |
| `LLM_API_KEY` | empty | Secret. Empty means offline mode |
| `RATE_LIMIT_PER_MINUTE` | `20` | AI requests allowed per IP address per minute |

## Other ways to run it

With Docker, in one step. Add `--env-file .env` to use an AI key.

```bash
docker build -t citylab . && docker run --rm -p 8000:8000 citylab
```

While changing the front end, run the backend with `--reload` and, in a second terminal, `cd frontend && npm run dev`.

## Speed, cost and logging

- **Statuses need no AI.** They are shown first, and the explanations fill in after.
- **About one small AI call per report**, kept in memory so the same results are not sent twice. In the
  [logged test calls](../backend/test-evidence/README.md), 13 explanations took 1.1 to 3.4 seconds, with a median of 1.6.
- **Audit log.** Every AI call is logged with the real provider, model, time and deployed commit, never prompts or patient data.
  `python backend/scripts/usage_stats.py` prints the totals.

## Assumptions and known failure cases

Both lists are kept in one place: [assumptions](../backend/README.md#assumptions-state-them-openly) and
[known failure cases](../backend/README.md#known-failure-cases).

## Tools used

Python 3.12, FastAPI, Pydantic · React, Vite, TypeScript, Tailwind · Google Gemini (`gemini-3.5-flash-lite`) at runtime ·
Vercel hosting · AI coding assistants were used during development.

## Project structure

```
api/index.py          Vercel entry point
backend/app/          FastAPI: pipeline/ (read, classify, explain, guard), llm/ (AI provider), compare.py, export.py, chat.py
backend/tests/        Python tests
frontend/             React page, with its own tests
data/lab_reports/     CityLab's reference files and 14 sample reports
documents/            Requirements, design, API contract, red-team questions, and notes from the hackathon day
```
