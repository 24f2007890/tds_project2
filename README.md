# tds_project2

LLM Analysis Quiz — server scaffold

This repository contains a starter server that accepts quiz POSTs (the grading system's POST),
verifies a secret, then uses a headless browser to visit the provided quiz URL, attempts to
extract an answer, and submits it to the quiz's submit endpoint.

Files added
- `app.py`: Flask server exposing `POST /quiz` which verifies `secret` and launches a background solver.
- `solver.py`: Playwright-based page fetcher/solver. Handles pages embedding base64 payloads via `atob(...)`.
- `requirements.txt`: Python dependencies.

Quick start

1. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install
```

2. Set your secret (the same value you fill in the Google Form):

```bash
export SECRET="your-secret-here"
```

3. Run the server:

```bash
python app.py
```

4. Test with the provided demo endpoint (replace `you@example.com` and your secret):

```bash
curl -X POST -H "Content-Type: application/json" \
	-d '{"email":"you@example.com","secret":"your-secret-here","url":"https://tds-llm-analysis.s-anand.net/demo"}' \
	http://localhost:8000/quiz
```

Notes and limitations
- This scaffold implements a general approach and a few heuristics (e.g. looks for `atob(...)` base64 payloads
	and JSON inside `<pre>` elements). The quiz tasks you receive may require additional code to parse PDFs,
	run data analysis, or produce image/chart answers. Extend `solver.py` to handle those cases.
- The server accepts the POST, returns `200` for a matching secret, and runs the solver in the background.
- Ensure the `SECRET` environment variable matches the value you submit in the Google Form.

PDF support
- `solver.py` now includes `extract_value_sum_from_pdf(pdf_path, column_name, page_number)` which uses `pdfplumber`
	to extract tables and compute the sum of numeric values in a named column. A simple test script is at
	`tests/run_pdf_test.py` which generates a sample PDF and verifies the extraction.

License
- This repo now has an `LICENSE` file with the MIT license.

Next steps you may want me to do for you
- Add support for PDF table extraction (e.g. `pdfplumber` or `tabula-py`).
- Add richer parsing and common answer types (boolean, JSON objects, base64 file attachments).
- Add tests that call the demo endpoint automatically.
