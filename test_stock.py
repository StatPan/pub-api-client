from src.pub_api_client.services.stock import StockClient
import json

def test():
    api_key = "lF2Troovy8WHzmjjGoOMyg7BPNXTkeri0//ATEYGBnEtQCSbdBmfB0SrE4gEHzAANPs5pegxILESomSg8kKCPQ=="
    client = StockClient(service_key=api_key)
    
    print("--- 2026년 2월 13일 주식 시세 수집 시작 ---")
    results = client.fetch_stock_prices(base_date="20260213", num_of_rows=5)
    
    if not results:
        print("데이터를 가져오지 못했습니다. (API 키 활성화 대기 중일 수 있음)")
    else:
        print(f"성공! {len(results)}건 수집 완료")
        print(json.dumps(results, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test()
