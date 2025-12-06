import requests
import json

# 测试新建对话 API
url = "http://localhost:8000/api/v1/conversation/new"
payload = {"user_id": "default", "title": "测试对话"}

print(f"Testing: POST {url}")
print(f"Payload: {json.dumps(payload, ensure_ascii=False)}")

try:
    response = requests.post(url, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    print(f"Response Body: {response.text}")
except Exception as e:
    print(f"Error: {e}")

# 测试获取对话历史 API
url2 = "http://localhost:8000/api/v1/conversation"
print(f"\n\nTesting: GET {url2}")

try:
    response2 = requests.get(url2)
    print(f"Status Code: {response2.status_code}")
    print(f"Response Body: {response2.text}")
except Exception as e:
    print(f"Error: {e}")
