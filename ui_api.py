# app.py

import asyncio
import os
import json
import numpy as np
import pandas as pd
import gradio as gr
from dotenv import load_dotenv
load_dotenv()
asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
import openai
from openai import OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# recommender_api_code.py 에 구현된 함수들 import
from recommender_api_intent import (
    predict_peaks_from_json,
    extract_weights_from_text,
    recommend_top_k_instances,
    calculate_instance_score
)
# 인스턴스 리스트 import
from instances import aws_vm_instances, gcp_vm_instances, azure_vm_instances

openai.api_key = os.getenv("OPENAI_API_KEY")

# ———————————————————————————————————————————————————————————————————————————
# 사용자 / 파일 설정
USERNAME = "t2.micro"
#FILEPATH = os.path.join("data", f"vm_peak_{USERNAME}.json")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
#FILEPATH = os.path.join(BASE_DIR, "data", f"vm_peak_{USERNAME}.json")
FILEPATH = os.path.join(BASE_DIR, "3m.json")  # 직접 경로 지정
INSTANCES = aws_vm_instances + gcp_vm_instances + azure_vm_instances

# GPT 분석용 시스템 프롬프트 (원하시는 대로 편집하세요)
SYSTEM_PROMPT = """
당신은 클라우드 성능 분석 및 인프라 최적화 분야의 전문가입니다.

사용자가 제공한 예측 피크값(CPU, 메모리, 디스크 I/O, 네트워크 트래픽)과 추천 인스턴스 목록을 기반으로:
1. 예측된 수치를 시스템 관점에서 해석(소수점 둘째 자리까지).
2. 최적 인스턴스 1개를 수치로 명확히 추천.
3. 나머지 인스턴스와 간단 비교.
4. 현재 인스턴스가 적합한지 판단
5. 현재 인스턴스 대비 업/다운그레이드 판단.
6. 성능·비용·자원 활용 근거 제시.

결론은 명확하고 간결하게 제시하세요.
"""
# ———————————————————————————————————————————————————————————————————————————

def chat_interface(user_text, chat_history):
    # 예외사항 (7.2 추가)
    if not user_text.strip() or user_text.strip() in [".", "..."]:
        return "🤖 클라우드 인스턴스 추천 시스템입니다. 무엇이든 말씀해 주세요.", chat_history, pd.DataFrame(), pd.DataFrame()
    # 1) 피크값 예측
    preds = predict_peaks_from_json(FILEPATH)  
    # 2) 사용자 요구로 가중치 추출
    weights = extract_weights_from_text(user_text) if user_text.strip() else None
    # 3) Top-5 VM 추천
    df_rec = recommend_top_k_instances(preds,
                                       instances=INSTANCES,
                                       weights=weights,
                                       k=5, eps=1e-6)
    current_inst = next(
        (inst for inst in INSTANCES if inst["name"] == USERNAME),
        None
    )
    if current_inst is None:
        raise RuntimeError(f"'{USERNAME}' 인스턴스를 INSTANCES에서 찾을 수 없습니다.")

    # 4) 현재 인스턴스 스코어 계산
    perf_score, price_score, total_score = calculate_instance_score(
    predicted_metrics=preds,
    instance_name=USERNAME,
    instances=INSTANCES,
    weights=weights
)
    # 4-1) 현재 인스턴스를 테이블 형태로 만들기
    #current_inst_df = pd.DataFrame([current_inst])[[
    #"csp", "name", "cpu", "memory", "disk_io", "traffic", "price_per_hour"
    #]].rename(columns={"name": "instance"})
    current_inst_df = pd.DataFrame([current_inst])[[
    "csp", "name"
    ]].rename(columns={"name": "instance"})
    current_inst_df["perf_score"] = perf_score
    current_inst_df["price_score"] = price_score
    current_inst_df["score"] = total_score


    # 5) GPT 분석 프롬프트 구성
    analysis_prompt = f"""
예측된 피크값:
- CPU: {preds['cpu']:.2f}%
- Memory: {preds['memory']:.2f}%
- Disk I/O: {preds['disk']:.2f} MB/s
- Network Traffic: {preds['traffic']:.2f} MB/s
- 현재 인스턴스: {USERNAME}
- 현재 인스턴스 점수 → perf: {perf_score:.3f}, price: {price_score:.3f}, total: {total_score:.3f}



추천 인스턴스 목록:
{df_rec.to_string(index=False)}

사용자 요구사항: {user_text}
"""
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": analysis_prompt}
        ],
        temperature=0.7
    )
    bot_reply = response.choices[0].message.content.strip()

    # 6) 채팅 히스토리 업데이트
    history = chat_history or []
    history.append((f"🙋 {user_text}", f"🤖 {bot_reply}"))

    # 반환: 입력 초기화, 챗봇 뷰 갱신, 인스턴스 스코어, 추천표
    return "", history, df_rec, current_inst_df
        #    f"{perf_score:.3f}", \
        #    f"{price_score:.3f}", \
        #    f"{total_score:.3f}", \
        

# ———————————————————————————————————————————————————————————————————————————
with gr.Blocks() as demo:
    gr.Markdown("## 🔮 피크값 기반 VM 인스턴스 추천 & 분석 시스템")
    gr.Markdown("아래 입력창에 요구사항을 입력하시면, 딱 맞는 인스턴스를 추천해드립니다!")
    gr.Markdown("perf_score: 인스턴스 성능이 요구치에 적합할수록 100점에 가까워요.")
    gr.Markdown("price_score: 인스턴스 가격이 저렴할수록 100점에 가까워요.")

    
    recommend_output  = gr.Dataframe(
        headers=["csp","instance","cpu","memory","disk_io","traffic","price_per_hour","perf_score","price_score","score"],
        label="✅ Top-5 VM 추천",
        wrap=False,
        elem_id="recommend_table"
    )
    current_instance_output = gr.Dataframe(
    headers=["csp", "instance", "cpu", "memory", "disk_io", "traffic", "price_per_hour", "perf_score", "price_score", "score"],
    label="🔎 현재 인스턴스 정보",
    wrap=False,
    elem_id="current_instance_table"
    )

    # perf_score_box  = gr.Textbox(label="📈 현재 인스턴스 성능 점수")
    # price_score_box = gr.Textbox(label="💲 현재 인스턴스 가격 점수")
    # total_score_box = gr.Textbox(label="🏆 현재 인스턴스 총 점수")

    chatbot           = gr.Chatbot(elem_id="chatbox", label="🤖 챗봇")
    user_input        = gr.Textbox(placeholder="예: 디스크 I/O가 가장 중요해요", lines=1)
    chat_state        = gr.State([])

   
    # 메시지 입력 시 처리
    user_input.submit(
        chat_interface,
        inputs=[user_input, chat_state],
        outputs=[
            user_input,    # 1) 입력창 비우기
            chatbot,       # 2) 챗봇
            # perf_score_box,# 3) perf
            # price_score_box,#4) price
            # total_score_box,#5) total
            recommend_output, #6) 추천표
            current_instance_output  #7) 추가
        ]
    )
    gr.Button("보내기").click(
        chat_interface,
        inputs=[user_input, chat_state],
        outputs=[
            user_input,
            chatbot,
            # perf_score_box,
            # price_score_box,
            # total_score_box,
            recommend_output,
            current_instance_output  #추가
        ]
    )

if __name__ == "__main__":
    demo.launch(debug=True)