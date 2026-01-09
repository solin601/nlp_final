/**
 * 네이버 블로그 검색 결과 페이지의 DOM 요소 선택자
 * - 검색 결과가 동적으로 로드될 때마다 이 선택자를 사용하여 요소를 찾음
 */
const SELECTORS = {
    blogItems: 'li.bx',
    blogLink: 'a.title_link'
};

/**
 * 분석 상태에 따른 스타일 설정
 */
const BADGE_STYLES = {
    DEFAULT: {
        backgroundColor: '#e0e0e0',
        color: '#666666',
        text: '검사하기'
    },
    PENDING: {
        backgroundColor: '#f0f0f0',
        color: '#666666',
        text: '검사중...'
    },
    VIRAL: {
        backgroundColor: '#ff4444',
        color: '#ffffff',
        text: '바이럴'
    },
    SAFE: {
        backgroundColor: '#44aa44',
        color: '#ffffff',
        text: '진짜'
    },
    ERROR: {
        backgroundColor: '#ff8800',
        color: '#ffffff',
        text: '오류'
    }
};

/**
 * 서버 요청 데이터 타입 정의
 * content-script.js -> background.js -> AWS 서버로 전달되는 요청 데이터
 */
class ViralCheckRequest {
    constructor(url) {
        this.url = url;
    }
}

/**
 * 서버 응답 데이터 타입 정의
 * background.js로부터 전달받는 응답 데이터 형식
 */
class ViralCheckResponse {
    constructor(url, isViral, error) {
        this.url = url;         // 검사한 URL
        this.isViral = isViral;   // 바이럴 여부
        this.error = error;     // 에러 발생 여부
    }
}

/**
 * 배지 생성 함수
 * @param {string} status - 배지 상태
 * @returns {HTMLElement} 생성된 배지 요소
 */
function createBadge(status = 'DEFAULT') {
    const badge = document.createElement('span');
    const style = BADGE_STYLES[status];
    
    badge.textContent = style.text;
    badge.style.cssText = `
        display: inline-block;
        padding: 2px 6px;
        margin-left: 8px;
        border-radius: 4px;
        font-size: 12px;
        font-weight: bold;
        background-color: ${style.backgroundColor};
        color: ${style.color};
        cursor: ${status === 'DEFAULT' ? 'pointer' : 'default'};
    `;
    
    badge.classList.add('viral-badge');
    return badge;
}

/**
 * 개별 URL 검사 함수
 * [통신 흐름]
 * content-script.js -> background.js: URL 검사 요청 전송
 * 
 * @param {string} url - 블로그 URL
 * @param {HTMLElement} badge - 배지 요소
 */
async function checkSingleUrl(url, badge) {
    console.log('[Content] URL 검사 요청:', url);
    
    // 검사중 상태로 변경
    badge.textContent = BADGE_STYLES.PENDING.text;
    badge.style.backgroundColor = BADGE_STYLES.PENDING.backgroundColor;
    badge.style.color = BADGE_STYLES.PENDING.color;
    badge.style.cursor = 'default';
    console.log('[Content] 배지 상태 변경: PENDING');

    try {
        // 검사 요청
        const request = new ViralCheckRequest(url);
        console.log('[Content] Background로 요청 전송:', request);
        
        chrome.runtime.sendMessage({
            action: 'checkUrls',
            data: [request.url]
        });
    } catch (error) {
        console.error('[Content] 요청 전송 실패:', error);
    }
}

/**
 * 검사 결과 표시 함수
 * background.js로부터 받은 검사 결과를 UI에 반영
 * 
 * @param {HTMLElement} badge - 배지 요소
 * @param {ViralCheckResponse} result - 검사 결과 객체
 */
function updateBadgeStatus(badge, result) {
    console.log('[Content] 배지 상태 업데이트:', result);
    
    const style = result.error ? BADGE_STYLES.ERROR : 
                 result.isViral ? BADGE_STYLES.VIRAL : 
                 BADGE_STYLES.SAFE;
    
    badge.textContent = style.text;
    badge.style.backgroundColor = style.backgroundColor;
    badge.style.color = style.color;
    
    console.log('[Content] 배지 스타일 적용 완료:', style.text);
}

/**
 * 초기 배지 추가 함수
 */
function addInitialBadges() {
    console.log('[Content] 초기 배지 추가 시작');
    
    document.querySelectorAll(SELECTORS.blogItems).forEach(item => {
        // 이미 배지가 있으면 패스
        if (item.querySelector('.viral-badge')) {
            console.log('[Content] 이미 배지 있음, 건너뜀');
            return;
        }
        
        const link = item.querySelector(SELECTORS.blogLink);
        if (!link) {
            console.log('[Content] 링크 요소 없음, 건너뜀');
            return;
        }
        
        const badge = createBadge();
        badge.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            checkSingleUrl(link.href, badge);
        });
        link.appendChild(badge);
        console.log('[Content] 새 배지 추가됨:', link.href);
    });
    
    console.log('[Content] 초기 배지 추가 완료');
}

/**
 * 결과 수신 리스너
 * [통신 흐름]
 * background.js -> content-script.js: 검사 결과 수신 및 UI 업데이트
 */
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    console.log('[Content] 메시지 수신:', message);
    
    if (message.action === 'analysisResult' && message.data && message.data.length > 0) {
        try {
            const rawResult = message.data[0];
            console.log('[Content] 결과 데이터 수신:', rawResult);
            
            // 받은 데이터를 ViralCheckResponse 객체로 변환
            const result = new ViralCheckResponse(
                rawResult.url,
                rawResult.isViral,
                rawResult.error
            );
            console.log('[Content] ViralCheckResponse 변환 완료:', result);
            
            const link = document.querySelector(`${SELECTORS.blogLink}[href="${result.url}"]`);
            if (!link) {
                console.log('[Content] 해당 URL의 링크를 찾을 수 없음:', result.url);
                return;
            }

            const badge = link.querySelector('.viral-badge');
            if (badge) {
                console.log('[Content] 배지 발견, 상태 업데이트 시작');
                updateBadgeStatus(badge, result);
            } else {
                console.log('[Content] 배지를 찾을 수 없음');
            }
        } catch (error) {
            console.error('[Content] 결과 처리 중 오류 발생:', error);
        }
    }
    return true;
});

/**
 * 페이지 변경 감지
 */
const observer = new MutationObserver(() => {
    addInitialBadges();
});

/**
 * 스크립트 초기화 함수
 * - 페이지 로드 상태에 따라 적절한 시점에 기능 실행
 */
function initialize() {
    const container = document.querySelector('#main_pack');
    if (container) {
        observer.observe(container, {
            childList: true,
            subtree: true
        });
        addInitialBadges();
    }
}

// 시작
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initialize);
} else {
    initialize();
} 