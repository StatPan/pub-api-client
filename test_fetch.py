import requests
import json
from urllib.parse import unquote

def run_test(year_month):
    api_key = "lF2Troovy8WHzmjjGoOMyg7BPNXTkeri0//ATEYGBnEtQCSbdBmfB0SrE4gEHzAANPs5pegxILESomSg8kKCPQ=="
    
    # 1. 인코딩된 키 그대로 URL에 포함 (가장 일반적인 해결책)
    url = f"http://apis.data.go.kr/1220000/Itemtrade/getItemtradeList?serviceKey={api_key}&strtYymm={year_month}&endYymm={year_month}&_type=json"
    
    print(f"--- [{year_month}] 데이터 수집 시도 (Raw Key) ---")
    try:
        res = requests.get(url, timeout=15)
        print(f"Status Code: {res.status_code}")
        if res.status_code == 200:
            content = res.json()
            # 결과 구조 확인
            print(json.dumps(content, indent=2, ensure_ascii=False)[:500])
            return True
        else:
            print(f"Response: {res.text[:100]}")
    except Exception as e:
        print(f"Error: {e}")
    
    # 2. 실패 시 디코딩된 키로 시도
    print(f"--- [{year_month}] 데이터 수집 시도 (Unquoted Key) ---")
    decoded_key = unquote(api_key)
    params = {
        "serviceKey": decoded_key,
        "strtYymm": year_month,
        "endYymm": year_month,
        "_type": "json"
    }
    try:
        res = requests.get("http://apis.data.go.kr/1220000/Itemtrade/getItemtradeList", params=params, timeout=15)
        print(f"Status Code: {res.status_code}")
        if res.status_code == 200:
            print("성공!")
            return True
        else:
            print(f"Response: {res.text[:100]}")
    except Exception as e:
        print(f"Error: {e}")
    
    return False

if __name__ == "__main__":
    # 2024년 11월로 먼저 확인 (안정적인 데이터 존재 시점)
    if not run_test(202411):
        print("\n2024년 데이터도 실패했습니다. 2025년 11월을 마지막으로 시도합니다.")
        run_test(202511)
