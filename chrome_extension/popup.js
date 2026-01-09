console.log('This is a popup!');

// 팝업 초기화
document.addEventListener('DOMContentLoaded', () => {
    const infoText = document.createElement('p');
    infoText.textContent = '각 블로그 게시글 옆의 "검사하기" 버튼을 클릭하여 바이럴 여부를 확인하세요.';
    infoText.style.cssText = `
        margin: 10px;
        color: #666;
        font-size: 14px;
        text-align: center;
    `;
    document.body.appendChild(infoText);
});