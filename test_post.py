import requests

url = "http://localhost:8000/quiz"
payload = {
    "email": "you@example.com",
    "secret": "test-secret",
    "url": "https://tds-llm-analysis.s-anand.net/demo"
}

resp = requests.post(url, json=payload, timeout=10)
print(resp.status_code)
print(resp.text)
