import os
import random
from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from openai import OpenAI

# .env 파일에서 환경변수 불러오기
load_dotenv()

# Upstage 연동을 위한 OpenAI 클라이언트 초기화
client = OpenAI(
    api_key=os.environ.get("UPSTAGE_API_KEY", "API키없음"),
    base_url="https://api.upstage.ai/v1/solar"
)

# FastAPI 어플리케이션 생성
app = FastAPI(title="저녁 메뉴 추천 챗봇 API", description="사용자의 취향에 맞춰 RAG 기반으로 저녁 메뉴를 추천합니다.")

# 정적 파일(HTML, CSS, JS) 서빙
app.mount("/static", StaticFiles(directory="static"), name="static")

# 요청 및 응답 데이터 모델
class ChatRequest(BaseModel):
    user_message: str

class ChatResponse(BaseModel):
    bot_response: str

# 1. 간단한 음식 데이터셋 (지식 베이스) 구성
# 자체적인 데이터베이스 역할을 수행하며 LLM이 이 안에서만 추천하도록 유도합니다.
MENU_DATABASE = [
    {"name": "김치찌개", "description": "돼지고기와 묵은지를 넣고 얼큰하게 끓여낸 찌개", "tags": ["따뜻함", "매움", "스트레스", "국물", "한식"]},
    {"name": "샐러드 파스타", "description": "신선한 채소와 상큼한 드레싱이 어우러진 차가운 파스타", "tags": ["가벼움", "건강", "다이어트", "차가움", "양식"]},
    {"name": "마라탕", "description": "알싸하게 매운 중국식 국물 요리로 원하는 재료를 담을 수 있음", "tags": ["매움", "스트레스", "국물", "자극적인", "중식"]},
    {"name": "초밥", "description": "신선한 해산물이 올라간 한 입 크기의 깔끔한 요리", "tags": ["깔끔함", "차가움", "가벼움", "해산물", "일식"]},
    {"name": "삼겹살 구이", "description": "지글지글 구워먹는 든든한 한국 대표 고기 요리", "tags": ["든든함", "기름진", "고기", "회식", "한식"]},
    {"name": "우동", "description": "가쓰오부시 육수에 굵고 쫄깃한 면발이 들어간 따뜻한 요리", "tags": ["따뜻함", "국물", "순함", "면", "일식"]},
    {"name": "치킨", "description": "바삭하게 튀겨내어 스트레스를 날려주는 영원한 야식의 강자", "tags": ["기름진", "바삭함", "스트레스", "고기", "야식"]},
    {"name": "비빔밥", "description": "각종 나물과 고추장, 참기름을 넣고 비벼먹는 든든한 밥", "tags": ["건강", "든든함", "채소", "매콤함", "한식"]}
]


# 2. 검색(Retrieval) 기능 구현 (키워드 매칭 기반)
def retrieve_menus(user_input: str, top_k: int = 2) -> list:
    """
    사용자 입력에서 태그 키워드가 포함되어 있는지 단순 매칭하여
    가장 관련성이 높은 메뉴 top_k개를 반환하는 함수입니다.
    """
    matched_menus = []
    
    for menu in MENU_DATABASE:
        score = 0
        # 메뉴 이름이나 태그가 사용자의 질문에 포함되어 있으면 관련도 점수 상승
        if menu["name"] in user_input:
            score += 3
        for tag in menu["tags"]:
            if tag in user_input:
                score += 1
                
        # 매칭되는 키워드가 하나라도 있다면 리스트에 추가
        if score > 0:
            matched_menus.append((score, menu))
            
    # 매칭된 데이터가 존재한다면 점수가 높은 순으로 정렬
    if matched_menus:
        matched_menus.sort(key=lambda x: x[0], reverse=True)
        # 상위 top_k 개의 데이터만 추출해서 반환
        return [item[1] for item in matched_menus[:top_k]]
    
    # 만약 매칭되는 키워드가 전혀 없다면, 무작위로 top_k개 추천
    return random.sample(MENU_DATABASE, min(top_k, len(MENU_DATABASE)))


@app.get("/")
def read_root():
    return FileResponse("static/index.html")


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    user_message = request.user_message
    
    # [RAG Step 1] 사용자 입력 분석 및 관련 데이터 검색
    retrieved_data = retrieve_menus(user_message, top_k=2)
    
    # 검색된 데이터를 문자열 형태로 보기 좋게 가공 (LLM이 읽기 쉬운 형태)
    context_str = ""
    for idx, menu in enumerate(retrieved_data, 1):
        tags_str = ", ".join(menu["tags"])
        context_str += f"{idx}. [{menu['name']}] 설명: {menu['description']} / 특징: {tags_str}\n"
    
    # 3. 프롬프트 구성 (RAG 적용)
    # [RAG Step 2] 기본 시스템 프롬프트에 검색된 정보(Context)를 합쳐서 전달합니다.
    system_prompt = f"""
당신은 친근하고 다정한 저녁 메뉴 추천 전문가입니다.
아래 제공된 [참고 음식 데이터]를 우선적으로 고려하되, 사용자의 기분이나 상황에 더 완벽하게 맞는 다른 메뉴가 있다면 자유롭게 추천해도 좋습니다.
사용자의 기분에 100% 공감해주며, 왜 이 메뉴를 추천하는지 다정하게 설명해주세요.
답변은 2~3문장 정도의 깔끔한 존댓말로 작성해주세요.

[참고 음식 데이터 (Context)]
{context_str}
"""
    
    try:
        # [RAG Step 3] LLM 생성 (Generation) 호출
        response = client.chat.completions.create(
            model="solar-1-mini-chat",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            temperature=0.5, # 정보 기반 답변을 위해 창의성(온도)을 살짝 낮춤
        )
        
        # AI의 최종 응답 반환
        ai_message = response.choices[0].message.content
        return ChatResponse(bot_response=ai_message)
        
    except Exception as e:
        # 에러 발생 시 처리
        return ChatResponse(bot_response=f"앗! 메뉴를 생각하다가 문제가 생겼어요: {str(e)}")
