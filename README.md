# CityLab Lab Report Explainer

A web app that reads a lab report, marks each test as Normal, Low, High or Urgent, and explains it in simple words, for patients who can't make sense of the numbers.

**Try it:** https://citylab-lab-explainer.vercel.app · [API docs](https://citylab-lab-explainer.vercel.app/api/docs)

![A report with an urgent result, compared with an older report of the same person](documents/screenshot.png)

I built it alone for the AI Hackathon at Tech Fusion 2026 (Bahria University, Islamabad), where it placed 3rd of 30.

## What you can do

- **Open a sample report**, or add your own by pasting text, choosing a PDF or taking a photo.
- **See what each result means**, in English or Urdu, with questions to ask your doctor.
- **Compare with an earlier report** and see what changed, such as "Moved from High to Normal".
- **Ask questions** about the open report. Questions about other patients are refused.
- **Export the results** as a spreadsheet or as FHIR, the format hospital systems use to exchange data.

## How it works

**Code does the medical math. AI only does the talking.**

```mermaid
flowchart LR
  A[Report] --> B[Read the tests] --> C[Convert units] --> D[Pick the range by age and sex] --> E[Status]
  E --> F[AI writes simple words] --> G[Safety check] --> H[You]
```

Plain Python decides every status, using ranges read from the lab's own files. Google Gemini only writes the explanation, and code checks it before you see it. If the AI is down, simpler text appears and the statuses stay the same.

If a report doesn't give the age or sex, the app asks. It never guesses.

## Run it

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 22 or newer. No AI key is needed.

```bash
uv venv --python 3.12 .venv && uv pip install -r backend/requirements.txt
cd frontend && npm ci && npm run build && cd ..
.venv/bin/uvicorn api.index:app --port 8000
```

Open http://localhost:8000. To run the tests:

```bash
cd backend && ../.venv/bin/pytest -q
cd ../frontend && npm test
```

## Limits

- It is not a diagnosis. Only a licensed doctor can diagnose a condition.
- The lab's files cover 10 tests, for adults aged 18 to 100. Anything else is marked "cannot be classified".
- Reading photos and unusual report layouts needs the AI, and it can misread them. You check the text from a photo first.
- The sample patients are made up. Nothing in this repo was tested with real patients.

More: [details and settings](documents/DETAILS.md) · [backend](backend/README.md) · [API contract](documents/CONTRACT.md)

## Licence

Code: [MIT](LICENSE). The files in `data/lab_reports/` belong to CityLab and the hackathon organisers and are not covered.
