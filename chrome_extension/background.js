/**
 * 서버 통신용 데이터 타입 정의
 * background.js <-> AWS 서버 간 통신에 사용
 */
class ViralCheckRequest {
    constructor(url) {
        this.url = url;
    }
}

/**
 * 서버 응답 데이터 타입 정의
 * AWS 서버 -> background.js -> content-script.js 순서로 전달되는 응답 데이터
 */
class ViralCheckResponse {
    constructor(url, isViral, error) {
        this.url = url;         // 검사한 URL
        this.isViral = isViral;   // 바이럴 여부
        this.error = error;     // 에러 발생 여부
    }
}

const API_CONFIG = {
    BASE_URL: 'http://43.201.149.253:8000',
    ENDPOINTS: {
        ANALYZE: '/analyze'  // 피싱 분석 엔드포인트 (POST 요청 처리)
    }
};

/**
 * 캐시 관리
 */
const cache = new Map();
const CACHE_DURATION = 1 * 60 * 60 * 1000; // 1시간

/**
 * URL 검사 함수
 * [통신 흐름]
 * 1. background.js -> AWS 서버: 검사 요청 전송
 * 2. AWS 서버 -> background.js: 검사 결과 수신
 */
async function checkUrl(url) {
    console.log('[Background] 검사 시작:', url);
    
    // 캐시된 결과가 있는지 확인
    if (cache.has(url)) {
        const cached = cache.get(url);
        if (Date.now() - cached.timestamp < CACHE_DURATION) {
            console.log('[Background] 캐시된 결과 반환:', cached.result);
            return cached.result;
        }
        console.log('[Background] 캐시 만료, 삭제:', url);
        cache.delete(url);
    }

    try {
        const request = new ViralCheckRequest(url);
        console.log('[Background] 서버로 요청 전송:', request);

        const response = await fetch(`${API_CONFIG.BASE_URL}${API_CONFIG.ENDPOINTS.ANALYZE}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(request)
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const rawResult = await response.json();
        console.log('[Background] 서버 응답 수신:', rawResult);

        const result = new ViralCheckResponse(url, rawResult.isViral, rawResult.error);
        console.log('[Background] 응답 변환 완료:', result);
        
        // 결과 캐시
        cache.set(url, {
            result,
            timestamp: Date.now()
        });
        console.log('[Background] 결과 캐시 저장 완료');

        return result;
    } catch (error) {
        console.error('[Background] 검사 중 오류 발생:', error);
        return new ViralCheckResponse(url, false, true);
    }
}

/**
 * 메시지 리스너
 * [통신 흐름]
 * 1. content-script.js -> background.js: URL 검사 요청 수신
 * 2. background.js -> AWS 서버: checkUrl 함수를 통해 검사 요청
 * 3. AWS 서버 -> background.js: 검사 결과 수신
 * 4. background.js -> content-script.js: 검사 결과 전송
 */
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    console.log('[Background] 메시지 수신:', message);
    
    if (message.action === 'checkUrls' && message.data) {
        const request = new ViralCheckRequest(message.data[0]);
        console.log('[Background] URL 검사 요청 처리:', request);
        
        checkUrl(request.url).then(result => {
            console.log('[Background] Content Script로 결과 전송:', result);
            chrome.tabs.sendMessage(sender.tab.id, {
                action: 'analysisResult',
                data: [result]
            }).catch(error => {
                console.error('[Background] 결과 전송 실패:', error);
            });
        }).catch(error => {
            console.error('[Background] URL 검사 실패:', error);
        });
    }
    return true;
});

/**
 * 확장프로그램 설치/업데이트 시 초기화
 */
chrome.runtime.onInstalled.addListener(() => {
    // 캐시 초기화
    cache.clear();
    
    // 기본 설정 저장
    chrome.storage.sync.set({
        settings: {
            autoCheck: true,
            autoHide: false
        }
    });
});

// 캐시 정리 (1시간마다)
setInterval(() => {
    const now = Date.now();
    for (const [key, value] of cache.entries()) {
        if (now - value.timestamp > CACHE_DURATION) {
            cache.delete(key);
        }
    }
}, CACHE_DURATION); 