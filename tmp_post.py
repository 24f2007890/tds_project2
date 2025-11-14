import requests, json
url = 'http://127.0.0.1:8000/solve'
payload={
    "email": "24f2007890@ds.study.iitm.ac.in",
    "secret": "test-secret",
    "url": "https://tds-llm-analysis.s-anand.net/demo"
}
try:
    r = requests.post(url, json=payload, timeout=30)
    print('POST', url, '->', r.status_code)
    try:
        print('RESP JSON:', json.dumps(r.json()))
    except Exception:
        print('RESP TEXT:', r.text[:2000])
except Exception as e:
    print('ERROR', e)
