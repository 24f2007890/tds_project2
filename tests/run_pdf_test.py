from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import os
from solver import extract_value_sum_from_pdf


def make_sample_pdf(path: str):
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    # write a small table as plain text (one per line)
    lines = ["name value", "a 10", "b 20", "c 30.5"]
    y = height - 72
    for ln in lines:
        c.drawString(72, y, ln)
        y -= 18
    c.showPage()
    c.save()


def main():
    path = "sample_table.pdf"
    make_sample_pdf(path)
    s = extract_value_sum_from_pdf(path, column_name="value", page_number=1)
    print("sum:", s)
    # Expected 10 + 20 + 30.5 = 60.5
    expected = 60.5
    if s is None:
        print("PDF parse returned None")
        raise SystemExit(2)
    if abs(s - expected) < 1e-6:
        print("PDF test passed")
        os.remove(path)
        raise SystemExit(0)
    else:
        print("PDF test failed, expected", expected)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
