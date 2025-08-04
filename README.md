# ☁️ AI 기반 클라우드 인스턴스 추천 시스템

### 동기

인스턴스 선택은 클라우드 엔지니어에 의해 수동으로 추천되는 방식이라는 것을 수업에서 배웠습니다.
여기서 AI 기반 자동화 시스템은 어떨까 하는 인사이트를 얻게 되어, 팀으로 진행한 프로젝트입니다.

### 소개

사용자의 입력(자연어 설명)과 리소스 사용 로그(JSON)를 바탕으로,  
OpenAI GPT와 XGBoost 예측 모델을 활용해 최적의 클라우드 VM 인스턴스를 추천해주는 챗봇 시스템입니다.

![screenshot](https://img.shields.io/badge/Built%20with-Python%203.10-blue)
![gradio](https://img.shields.io/badge/UI-Gradio%20App-brightgreen)
![LLM](https://img.shields.io/badge/LLM-GPT--3.5--Turbo-yellow)

---

## 🧠 주요 기능

- 📈 리소스 로그(JSON) 기반 피크 부하 예측 (XGBoost 모델 사용)
- 🧠 자연어 기반 요구사항 분석 (GPT Prompt Engineering)
- 🧮 성능/가격 가중치를 반영한 Top-K VM 인스턴스 추천
- 🤖 현재 인스턴스와의 비교 평가
- 💬 Gradio 기반 챗봇 인터페이스 제공

---

## 🗂️ 폴더 구조

├── ui_api.py # Gradio UI 및 챗봇 동작

├── recommender_api_intent.py # 피크 예측, 가중치 추출, 추천 로직

├── instances.py # AWS, GCP, Azure VM 인스턴스 목록

├── 3m.json # 리소스 사용 로그 샘플

├── models/ # 학습된 XGBoost 모델 (.pkl)

└── README.md # 프로젝트 설명

---

