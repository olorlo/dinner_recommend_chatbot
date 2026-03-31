document.addEventListener('DOMContentLoaded', () => {
    const chatBox = document.getElementById('chat-box');
    const userInput = document.getElementById('user-input');
    const sendButton = document.getElementById('send-button');

    // 스크롤을 항상 아래로 유지하는 함수
    function scrollToBottom() {
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    // 화면에 메시지를 추가하는 함수
    function appendMessage(text, sender) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message');
        
        if (sender === 'user') {
            messageDiv.classList.add('user-message');
        } else {
            messageDiv.classList.add('bot-message');
        }
        
        messageDiv.textContent = text;
        chatBox.appendChild(messageDiv);
        scrollToBottom();
    }

    // 로딩 인디케이터(입력중...)를 보여주는 함수
    function showTypingIndicator() {
        const typingDiv = document.createElement('div');
        typingDiv.classList.add('typing-indicator');
        typingDiv.id = 'typing-indicator';
        
        for (let i = 0; i < 3; i++) {
            const dot = document.createElement('div');
            dot.classList.add('typing-dot');
            typingDiv.appendChild(dot);
        }
        
        chatBox.appendChild(typingDiv);
        scrollToBottom();
    }

    // 로딩 인디케이터 숨기는 함수
    function hideTypingIndicator() {
        const typingDiv = document.getElementById('typing-indicator');
        if (typingDiv) {
            typingDiv.remove();
        }
    }

    // FastAPI 백엔드로 메시지 전송 및 응답 수신
    async function sendMessage() {
        const text = userInput.value.trim();
        if (!text) return;

        // 1. 사용자 입력 지우기 및 버튼 비활성화
        userInput.value = '';
        userInput.disabled = true;
        sendButton.disabled = true;

        // 2. 화면에 사용자 메시지 표시
        appendMessage(text, 'user');
        
        // 3. 로딩 애니메이션 표시
        showTypingIndicator();

        try {
            // FastAPI의 /chat 엔드포인트로 POST 요청
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ user_message: text })
            });

            if (!response.ok) {
                throw new Error('서버와 통신 중 문제가 발생했습니다.');
            }

            const data = await response.json();
            
            // 4. 로딩 숨기고 봇 응답 랜더링
            hideTypingIndicator();
            appendMessage(data.bot_response, 'bot');

        } catch (error) {
            console.error('Error:', error);
            hideTypingIndicator();
            appendMessage('죄송합니다. 오류가 발생했습니다: ' + error.message, 'bot');
        } finally {
            // 상태 원상복구
            userInput.disabled = false;
            sendButton.disabled = false;
            userInput.focus();
        }
    }

    // 보내기 버튼 클릭 이벤트
    sendButton.addEventListener('click', sendMessage);

    // 엔터키 입력 이벤트
    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendMessage();
        }
    });
});
