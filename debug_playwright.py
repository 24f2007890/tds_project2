from playwright.sync_api import sync_playwright

url = "https://tds-llm-analysis.s-anand.net/demo"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(url, wait_until="networkidle", timeout=60000)
    try:
        pre_text = page.inner_text('pre')
    except Exception as e:
        pre_text = None
    print("--- PRE TEXT ---")
    print(pre_text)
    print("--- BODY TEXT ---")
    print(page.inner_text('body'))
    print("--- PAGE CONTENT SNIPPET ---")
    print(page.content()[:2000])
    browser.close()
