import requests
from bs4 import BeautifulSoup
import pandas as pd
import json
import os
from datetime import datetime

class RadiationCrawler:
    def __init__(self, url):
        self.url = url
        self.data = []

    def fetch_html(self):
        try:
            response = requests.get(self.url)
            response.raise_for_status()
            return response.text
        except requests.RequestException as e:
            print(f"Error fetching URL: {e}")
            return None

    def parse_data(self, html):
        if not html:
            return

        soup = BeautifulSoup(html, 'html.parser')
        
        # "연구원 주변 방사선량률" 섹션 탐색
        target_header = soup.find(string=lambda text: "연구원 주변 방사선량률" in text if text else False)
        if not target_header:
            print("Could not find the '연구원 주변 방사선량률' section.")
            return

        # 데이터 파싱 (List Item 구조)
        list_items = soup.find_all('li')
        
        target_locations = [
            "기상탑", "골프장북쪽", "본관동 동쪽", "기숙사 (정문앞)", 
            "하나로 서쪽", "제6연구동", "구즉도서관", "구룡지", "정문앞 지표수",
            "연산주말농장" # Reference
        ]
        
        extracted_data = []
        
        for item in list_items:
            text_content = item.get_text(separator='|', strip=True)
            parts = [p.strip() for p in text_content.split('|') if p.strip()]
            
            found_location = None
            for loc in target_locations:
                if loc in text_content:
                    found_location = loc
                    break
            
            if found_location:
                try:
                    # 첫 번째 실수(float) 값을 방사선량으로 추출
                    value = None
                    for part in parts:
                        try:
                            val = float(part)
                            value = val
                            break
                        except ValueError:
                            continue
                    
                    if value is not None:
                        record = {
                            "location": found_location,
                            "value": value,
                            "timestamp": datetime.now().isoformat()
                        }
                        
                        # 중복 제거
                        if not any(d['location'] == found_location for d in extracted_data):
                            extracted_data.append(record)
                            
                except Exception as e:
                    print(f"Error parsing item for {found_location}: {e}")
                    continue
                        
        self.data = extracted_data
        return extracted_data

    def save_to_csv(self, filename="radiation_data.csv"):
        if not self.data:
            return
        
        df = pd.DataFrame(self.data)
        if os.path.exists(filename):
            df.to_csv(filename, mode='a', header=False, index=False, encoding='utf-8-sig')
        else:
            df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"Data saved to {filename}")

    def save_to_json(self, filename="radiation_data.json"):
        if not self.data:
            return
            
        existing_data = []
        if os.path.exists(filename):
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
            except json.JSONDecodeError:
                pass
        
        existing_data.extend(self.data)
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=4)
        print(f"Data saved to {filename}")

    def analyze_data(self):
        if not self.data:
            return

        print("\n--- Analysis Report ---")
        
        # Pandas DataFrame 생성
        df = pd.DataFrame(self.data)
        
        # 기준값(논산)과 대전 데이터 분리
        nonsan_row = df[df['location'].str.contains("연산주말농장")]
        daejeon_df = df[~df['location'].str.contains("연산주말농장")]
        
        if not nonsan_row.empty:
            ref_value = nonsan_row.iloc[0]['value']
            print(f"Reference (Nonsan - 연산주말농장): {ref_value} uSv/h")
            
            print("\nComparison (Daejeon vs Reference):")
            # 차이 계산 및 출력
            for _, row in daejeon_df.iterrows():
                diff = row['value'] - ref_value
                status = "HIGHER" if diff > 0 else "LOWER"
                print(f"- {row['location']}: {row['value']} uSv/h ({status} by {abs(diff):.3f})")
        else:
            print("Reference data (Nonsan) not found.")
            
        # 대전 지역 평균 계산
        if not daejeon_df.empty:
            avg_val = daejeon_df['value'].mean()
            print(f"\nAverage Radiation in Daejeon sites: {avg_val:.3f} uSv/h")

if __name__ == "__main__":
    URL = "https://www.kaeri.re.kr/radiationInfo/list;jsessionid=49B58E69C05779B7C4CBE1E80499F994?menuId=MENU00392&siteId=null"
    crawler = RadiationCrawler(URL)
    html = crawler.fetch_html()
    if html:
        data = crawler.parse_data(html)
        if data:
            print(f"Successfully extracted {len(data)} records.")
            crawler.save_to_csv("radiation_data.csv")
            crawler.save_to_json("radiation_data.json")
            crawler.analyze_data()
        else:
            print("Failed to extract data.")
