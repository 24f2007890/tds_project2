import re
import json
import time
import logging
import requests

from playwright.sync_api import sync_playwright
import tempfile
import pdfplumber
from urllib.parse import urljoin

def extract_value_sum_from_pdf(pdf_path: str, column_name: str = "value", page_number: int = 2):
    """Open a PDF and extract the sum of the numeric values in a named column on given page.

    page_number is 1-based (so page 2 is page_number=2).
    Returns a float sum or None if extraction failed.
    """
    try:
        logging.info("Opening PDF %s to extract column '%s' on page %d", pdf_path, column_name, page_number)
        with pdfplumber.open(pdf_path) as pdf:
            if page_number - 1 >= len(pdf.pages):
                logging.warning("Requested page %d not present in PDF (pages=%d)", page_number, len(pdf.pages))
                return None
            page = pdf.pages[page_number - 1]
            # Try table extraction
            tables = page.extract_tables()
            if not tables:
                logging.warning("No tables found on page %d — falling back to text parsing", page_number)
                # Fallback: try to parse plain text lines
                try:
                    text = page.extract_text()
                    if not text:
                        logging.warning("No text extracted from page %d", page_number)
                        return None
                    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                    # Find header line that contains the column name
                    header_idx = None
                    for i, ln in enumerate(lines[:3]):
                        if column_name.lower() in ln.lower():
                            header_idx = i
                            break
                    start = header_idx + 1 if header_idx is not None else 0
                    total = 0.0
                    for ln in lines[start:]:
                        parts = ln.split()
                        if not parts:
                            continue
                        # assume last token is the numeric value
                        s = parts[-1].replace(",", "")
                        try:
                            total += float(s)
                        except Exception:
                            logging.debug("Skipping non-numeric text token: %s", s)
                    logging.info("Computed sum from text fallback for column '%s' = %s", column_name, total)
                    return total
                except Exception:
                    logging.exception("Text fallback for PDF extraction failed")
                    return None
            # Search for a table that contains the column_name in headers
            for table in tables:
                # table is a list of rows (each row: list of cells)
                header = table[0]
                try:
                    idx = [h.strip().lower() if h else "" for h in header].index(column_name.lower())
                except ValueError:
                    continue
                total = 0.0
                for row in table[1:]:
                    cell = row[idx] if idx < len(row) else None
                    if not cell:
                        continue
                    # clean numeric value
                    s = str(cell).strip().replace(",", "")
                    try:
                        val = float(s)
                        total += val
                    except Exception:
                        logging.debug("Skipping non-numeric cell: %s", s)
                logging.info("Computed sum for column '%s' = %s", column_name, total)
                return total
            logging.warning("No table with column '%s' found", column_name)
            return None
    except Exception:
        logging.exception("PDF extraction failed")
        return None

logging.basicConfig(level=logging.INFO)


def solve_task(email: str, secret: str, url: str) -> None:
    """Visit the given quiz URL, attempt to extract an answer, and POST it to the provided submit URL.

    This is a general-purpose starter implementation. It handles pages that embed a base64
    payload via `atob(...)` (see the project sample). If an explicit `"answer"` is found in the
    decoded payload and a `/submit` URL is present, it will POST the answer back.
    """
    start = time.time()
    try:
        logging.info(f"Solving {url} for {email}")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="networkidle", timeout=60000)

            content = page.content()
            body_text = page.inner_text("body")

            # 0) Look for a visible <pre> JSON block that instructs posting
            try:
                pre_text = page.inner_text("pre")
            except Exception:
                pre_text = None

            if pre_text:
                logging.info("Found <pre> text on page (len=%d), attempting to parse JSON", len(pre_text))
                # Attempt to extract JSON from the pre block
                try:
                    # Clean up any stray non-JSON text around the block
                    json_text = pre_text.strip()
                    # Some pages include explanatory text before/after the JSON; try to find first { ... }
                    jmatch = re.search(r"(\{[\s\S]*\})", json_text)
                    if jmatch:
                        raw = jmatch.group(1)
                    else:
                        raw = json_text
                    # Remove any HTML tags that may appear inside the JSON (e.g., <span class="origin">...)</
                    raw_clean = re.sub(r"<[^>]+>", "", raw)
                    logging.info("Raw JSON snippet length %d after tag-clean", len(raw_clean))
                    payload = json.loads(raw_clean)
                    logging.info("Parsed JSON from <pre>")
                    # Fill in required fields from our invocation
                    payload["email"] = email
                    payload["secret"] = secret
                    payload["url"] = url

                    # Find a submit URL on the rendered page text
                    submit_match = re.search(r"https?://[A-Za-z0-9_./:-]+/submit", page.inner_text("body"))
                    if submit_match:
                        submit_url = submit_match.group(0)
                        logging.info(f"Submitting parsed JSON to {submit_url}")
                        resp = requests.post(submit_url, json=payload, timeout=30)
                        logging.info("Submission response: %s %s", resp.status_code, resp.text)
                        browser.close()
                        return
                except Exception:
                    logging.exception("Failed to parse/submit JSON from <pre> (visible)")
            else:
                # Fallback: extract the raw <pre> HTML from page content and clean tags inside it
                pre_html_match = re.search(r"<pre>([\s\S]*?)</pre>", content, re.I)
                if pre_html_match:
                    raw_html = pre_html_match.group(1)
                    try:
                        raw_clean = re.sub(r"<[^>]+>", "", raw_html)
                        logging.info("Found raw <pre> in content (len=%d), attempting to parse after cleaning", len(raw_clean))
                        payload = json.loads(raw_clean)
                        payload["email"] = email
                        payload["secret"] = secret
                        payload["url"] = url
                        submit_match = re.search(r"https?://[A-Za-z0-9_./:-]+/submit", content)
                        if submit_match:
                            submit_url = submit_match.group(0)
                            logging.info(f"Submitting parsed JSON (from raw pre) to {submit_url}")
                            resp = requests.post(submit_url, json=payload, timeout=30)
                            logging.info("Submission response: %s %s", resp.status_code, resp.text)
                            browser.close()
                            return
                    except Exception:
                        logging.exception("Failed to parse/submit JSON from <pre> (raw content)")

            # 1) Look for atob('...') base64 payload in scripts
            m = re.search(r"atob\(\s*['\"]([A-Za-z0-9+/=\n\r]+)['\"]\s*\)", content)
            if m:
                b64 = m.group(1)
                try:
                    import base64

                    decoded = base64.b64decode(b64).decode("utf-8", errors="ignore")
                    logging.info("Decoded base64 payload from page")

                    # Look for JSON inside <pre> ... </pre>
                    pre = re.search(r"<pre>(.*?)</pre>", decoded, re.S)
                    if pre:
                        raw = pre.group(1).strip()
                        try:
                            payload = json.loads(raw)
                            logging.info("Parsed JSON payload from page pre tag")
                            answer = payload.get("answer")
                            # try to find a submit URL on page or inside decoded payload
                            submit_match = re.search(r"https?://\S+/submit", content)
                            if not submit_match:
                                submit_match = re.search(r"https?://\S+/submit", decoded)
                            if answer is not None and submit_match:
                                submit_url = submit_match.group(0)
                                post = {"email": email, "secret": secret, "url": url, "answer": answer}
                                logging.info(f"Submitting answer to {submit_url}: {post}")
                                resp = requests.post(submit_url, json=post, timeout=30)
                                logging.info("Submission response: %s %s", resp.status_code, resp.text)
                                browser.close()
                                return
                        except Exception:
                            logging.exception("Failed to parse JSON from decoded payload")
                except Exception:
                    logging.exception("base64 decode failed")

            # 2) Fallback: try to find a numeric answer in visible text
            m2 = re.search(r'"answer"\s*:\s*([0-9]+)', body_text)
            if m2:
                answer = int(m2.group(1))
                submit_match = re.search(r"https?://\S+/submit", content)
                if submit_match:
                    submit_url = submit_match.group(0)
                    post = {"email": email, "secret": secret, "url": url, "answer": answer}
                    logging.info(f"Submitting fallback answer to {submit_url}: {post}")
                    resp = requests.post(submit_url, json=post, timeout=30)
                    logging.info("Submission response: %s", resp.status_code)
                    browser.close()
                    return

            # 2b) Look for a PDF to download and compute the requested sum
            # Find a PDF link (absolute or relative)
            pdf_match = re.search(r"https?://\S+\.pdf", content)
            if not pdf_match:
                href_match = re.search(r'href=["\']([^"\']+\.pdf)["\']', content, re.I)
                if href_match:
                    pdf_url = urljoin(url, href_match.group(1))
                else:
                    pdf_url = None
            else:
                pdf_url = pdf_match.group(0)

            if pdf_url:
                logging.info("Found PDF URL: %s", pdf_url)
                # Heuristics to determine page number and column name
                page_num = 1
                pn = re.search(r"page\s*(\d+)", body_text, re.I)
                if pn:
                    try:
                        page_num = int(pn.group(1))
                    except Exception:
                        pass
                # column name heuristics
                col = "value"
                colm = re.search(r"sum of the [\"']?([^\"'\s]+)[\"']? column", body_text, re.I)
                if colm:
                    col = colm.group(1)
                else:
                    cm2 = re.search(r'sum of the [\"\']([^\"\']+)[\"\']', body_text, re.I)
                    if cm2:
                        col = cm2.group(1)

                # Download the PDF to a temp file
                try:
                    r = requests.get(pdf_url, stream=True, timeout=30)
                    r.raise_for_status()
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as fh:
                        for chunk in r.iter_content(8192):
                            fh.write(chunk)
                        tmp_pdf = fh.name
                    logging.info("Downloaded PDF to %s", tmp_pdf)
                    total = extract_value_sum_from_pdf(tmp_pdf, column_name=col, page_number=page_num)
                    try:
                        os.unlink(tmp_pdf)
                    except Exception:
                        pass
                    if total is not None:
                        # If integer, send as int
                        ans = int(total) if abs(total - int(total)) < 1e-9 else total
                        submit_match = re.search(r"https?://[A-Za-z0-9_./:-]+/submit", content)
                        if not submit_match:
                            # try body_text
                            submit_match = re.search(r"https?://[A-Za-z0-9_./:-]+/submit", body_text)
                        if submit_match:
                            submit_url = submit_match.group(0)
                            post = {"email": email, "secret": secret, "url": url, "answer": ans}
                            logging.info(f"Submitting PDF-derived answer to %s: %s", submit_url, post)
                            resp = requests.post(submit_url, json=post, timeout=30)
                            logging.info("Submission response: %s %s", resp.status_code, resp.text)
                            browser.close()
                            return
                except Exception:
                    logging.exception("Failed to download or process PDF %s", pdf_url)

            # 3) If we couldn't solve, save a snapshot for manual debugging
            logging.warning("Could not auto-solve, saving snapshot for inspection")
            page.screenshot(path=f"snapshot-{int(start)}.png", full_page=True)
            with open(f"page-{int(start)}.html", "w", encoding="utf-8") as fh:
                fh.write(content)
            browser.close()
    except Exception:
        logging.exception("Solver failed")
