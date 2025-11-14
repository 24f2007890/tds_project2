import threading
import json
import os
from http.server import SimpleHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse
import socketserver
import time

from solver import solve_task
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter


ASSET_DIR = os.path.join(os.path.dirname(__file__), "quiz_assets")
os.makedirs(ASSET_DIR, exist_ok=True)


def make_test_pdf(path):
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    lines = ["name value", "a 10", "b 20", "c 30.5"]
    y = height - 72
    for ln in lines:
        c.drawString(72, y, ln)
        y -= 18
    c.showPage()
    c.save()


class QuizHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/submit":
            length = int(self.headers.get('content-length', 0))
            body = self.rfile.read(length)
            try:
                payload = json.loads(body)
            except Exception:
                payload = None
            print("Received submission:", payload)
            resp = {"correct": True, "reason": "ok"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()


def run_server(port=9002):
    os.chdir(ASSET_DIR)
    httpd = HTTPServer(('0.0.0.0', port), QuizHandler)
    print(f"Serving test assets on http://0.0.0.0:{port}")
    httpd.serve_forever()


def main():
    port = 9002
    # create pdf and html
    pdf_path = os.path.join(ASSET_DIR, "file.pdf")
    make_test_pdf(pdf_path)
    html = f'''<html><body>
<p>Q: What is the sum of the "value" column on page 1?</p>
<p>Download the file <a href="/file.pdf">here</a>.</p>
<p>Post your answer to http://localhost:{port}/submit</p>
</body></html>'''
    with open(os.path.join(ASSET_DIR, "quiz.html"), "w", encoding="utf-8") as fh:
        fh.write(html)

    server_thread = threading.Thread(target=run_server, args=(port,), daemon=True)
    server_thread.start()
    time.sleep(1)

    quiz_url = f"http://localhost:{port}/quiz.html"
    print("Calling solve_task on", quiz_url)
    solve_task("tester@example.com", "test-secret", quiz_url)


if __name__ == "__main__":
    main()
