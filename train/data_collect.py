from bs4 import BeautifulSoup
import re
import time
import urllib.request
import json
from selenium import webdriver
from selenium.webdriver.common.by import By
import pandas as pd
import os

# 1. 크롬 드라이버 설정
options = webdriver.ChromeOptions()
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option("useAutomationExtension", False)
driver = webdriver.Chrome(options=options)
driver.implicitly_wait(3)

# 2. 네이버 Open API 인증 정보 입력 (본인 계정에서 발급받은 client_id와 client_secret 사용)
client_id = ''
client_secret = ''

# 3. blog.csv가 이미 존재하면 기존 데이터 불러오기
if os.path.exists('blog.csv'):
    existing_df = pd.read_csv('blog.csv')
    existing_urls = set(existing_df['url'].tolist())
    print(f"기존 blog.csv에서 {len(existing_urls)}개의 URL을 불러왔습니다.")
else:
    existing_df = pd.DataFrame(columns=['title', 'content', 'images', 'url'])
    existing_urls = set()

# 4. 검색 키워드 및 설정 입력
keword = input("검색할 키워드를 입력해주세요: ")
encText = urllib.parse.quote(keword)

end = input("\n크롤링을 끝낼 위치를 입력해주세요. (기본값:1, 최대값:100): ")
if end == "":
    end = 1
else:
    end = int(end)
print(f"\n1 ~ {end} 페이지까지 크롤링을 진행합니다.")

display = input("\n한 번에 가져올 페이지 개수를 입력해주세요 (기본값:10, 최대값:100): ")
if display == "":
    display = 10
else:
    display = int(display)
print(f"\n한 번에 가져올 페이지: {display}개")

# 5. 네이버 Open API를 통해 블로그 글의 URL과 제목 수집
pattern1 = '<[^>]*>'
naver_urls, titles = [], []

for start in range(end):
    url = (
        "https://openapi.naver.com/v1/search/blog?query=" + encText +
        "&start=" + str(start * display + 1) +
        "&display=" + str(display)
    )
    request = urllib.request.Request(url)
    request.add_header("X-Naver-Client-Id", client_id)
    request.add_header("X-Naver-Client-Secret", client_secret)

    try:
        response = urllib.request.urlopen(request)
        rescode = response.getcode()
        if rescode == 200:
            response_body = response.read()
            data = json.loads(response_body.decode('utf-8'))['items']
            for row in data:
                link = row['link']
                # 이미 수집된 URL이 아니면 목록에 추가
                if ('blog.naver' in link) and (link not in naver_urls) and (link not in existing_urls):
                    naver_urls.append(link)
                    title = re.sub(pattern=pattern1, repl='', string=row['title'])
                    titles.append(title)
            time.sleep(1)
        else:
            print("Error Code:", rescode)
    except Exception as e:
        print("API 요청 에러:", e)

# 6. 블로그 본문 및 이미지 수집
contents = []
image_links = []

try:
    for i, link in enumerate(naver_urls):
        print(f"크롤링 중: {link}")
        driver.get(link)
        time.sleep(2)

        # iframe 진입
        try:
            iframe = driver.find_element(By.ID, "mainFrame")
            driver.switch_to.frame(iframe)
        except Exception as e:
            print(f"iframe 탐색 실패: {e}")
            contents.append('iframe 없음')
            image_links.append('')
            continue

        source = driver.page_source
        html = BeautifulSoup(source, "html.parser")

        # 본문 내용 추출 (div.se-main-container)
        content = html.select("div.se-main-container")
        content_str = ''.join(str(content))
        content_text = re.sub(pattern=pattern1, repl='', string=content_str)
        pattern2 = """[\n\n\n\n\n// flash 오류를 우회하기 위한 함수 추가\nfunction _flash_removeCallback() {}"""
        content_text = content_text.replace(pattern2, '').replace('\n', '').replace('\u200b', '')
        contents.append(content_text)

        # 본문 내 이미지 src 추출
        imgs = html.select("div.se-main-container img")
        img_srcs = [img.get('src') for img in imgs if img.get('src')]
        image_links.append(';'.join(img_srcs))

        driver.switch_to.default_content()

except Exception as e:
    print(f"에러 발생: {e}")
    contents.append('error')
    image_links.append('')

# 7. 새 데이터프레임 생성 및 병합 후 저장
new_df = pd.DataFrame({
    'title': titles,
    'content': contents,
    'images': image_links,
    'url': naver_urls
})

combined_df = pd.concat([existing_df, new_df], ignore_index=True)
combined_df.to_csv('blog.csv', index=False, encoding='utf-8-sig')
print(f"\n크롤링 완료! 총 {len(combined_df)}개의 글이 blog.csv에 저장되었습니다.")
