# recommender.py
from dotenv import load_dotenv
import openai
from openai import OpenAI
client = OpenAI()
import os
import json
import glob
import joblib
import pandas as pd
from instances import aws_vm_instances, gcp_vm_instances, azure_vm_instances

load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

# ─────────────────────────────────────────────────────────────────────────────
# 1) XGBoost 모델이 저장된 디렉토리
MODEL_DIR = "models"

# 2) 학습 시 사용한 feature-타겟 맵
FEATURES_MAP = {
    'CPU Usage (%)':          ['CPU Usage (%)', 'Memory Usage (%)', 'Disk I/O (MB/s)'],
    'Memory Usage (%)':       ['Memory Usage (%)', 'CPU Usage (%)', 'Disk I/O (MB/s)'],
    'Disk I/O (MB/s)':        ['Disk I/O (MB/s)', 'CPU Usage (%)', 'Memory Usage (%)'],
    'Network Traffic (MB/s)': ['Network Traffic (MB/s)', 'CPU Usage (%)']
}

# 3) VM 인스턴스 통합 목록 & 필드명 통일
total_instances = aws_vm_instances + gcp_vm_instances + azure_vm_instances
for inst in total_instances:
    inst["disk"]    = inst.get("disk_io", 0)
    inst["traffic"] = inst.get("max_network", 0)
for inst in aws_vm_instances:
    inst["csp"]     = "AWS"
for inst in gcp_vm_instances:
    inst["csp"]     = "GCP"
for inst in azure_vm_instances:
    inst["csp"]     = "Azure"
# ─────────────────────────────────────────────────────────────────────────────

def _safe_name(target_col: str) -> str:
    """모델 파일명용 안전한 이름 변환"""
    return (target_col
            .replace(' ', '_')
            .replace('(', '')
            .replace(')', '')
            .replace('%', 'percent')
            .replace('/', '_'))

def load_models(model_dir: str = MODEL_DIR) -> dict:
    """각 메트릭별로 저장된 XGBRegressor 모델 로드"""
    models = {}
    for target in FEATURES_MAP:
        fname = f"{_safe_name(target)}_xgb.pkl"
        path  = os.path.join(model_dir, fname)
        if not os.path.exists(path):
            raise FileNotFoundError(f"모델 파일이 없습니다: {path}")
        models[target] = joblib.load(path)
    return models

def make_last_window(df: pd.DataFrame, feature_cols: list, seq_len: int) -> pd.DataFrame:
    """
    df: timestamp 기준 정렬 완료된 DataFrame  
    feature_cols: 특성 컬럼 리스트  
    seq_len: 학습 시 사용한 시퀀스 길이  
    return: 모델 입력용 2D numpy array (1 x (seq_len*len(feature_cols)))
    """
    return df[feature_cols].iloc[-seq_len:].values.flatten()[None, :]

def predict_peaks_from_json(json_path: str, seq_len: int = 36) -> dict:
    """
    단일 JSON 파일에서 각 메트릭 피크값 예측  
    return: {'cpu':float, 'memory':float, 'disk':float, 'traffic':float}
    """
    df = pd.read_json(json_path)
    df = df.sort_values('timestamp').reset_index(drop=True)
    models = load_models()

    # XGB 모델 예측 결과를 lower-case key로 매핑
    preds = {}
    for metric_key, feat_cols in FEATURES_MAP.items():
        model = models[metric_key]
        X_win = make_last_window(df, feat_cols, seq_len)
        peak = float(model.predict(X_win)[0])
        # 키를 recommend 함수와 호환되는 형태로 변환
        key_map = {
            'CPU Usage (%)':           'cpu',
            'Memory Usage (%)':        'memory',
            'Disk I/O (MB/s)':         'disk',
            'Network Traffic (MB/s)':  'traffic'
        }
        preds[key_map[metric_key]] = peak
    return preds


def extract_weights_from_text(user_text):
    """
    사용자 자연어로부터 cpu, memory, disk, traffic, price 가중치를
    JSON 형태로 뽑아옵니다. 응답에 혹시 남은 코드 펜스는 모두 제거!
    """
    prompt = f"""
아래 문장은 사용자가 클라우드 VM 서비스를 어떻게 사용할지를 설명한 자연어입니다.  
이 설명을 바탕으로 VM 서비스에서 가장 중요한 자원(CPU, Memory, Disk I/O, Network Traffic, Price)의  
상대적 중요도를 0.0에서 1.0 사이의 값으로 **정확히 정량화**해주세요.  
모든 값의 합은 반드시 **1.0**이 되어야 합니다. 또한 정확히 0이 되는 값은 없도록 하세요. 최소 가중치는 0.01입니다.

## 각 자원 정의
- **CPU**: 처리 성능과 동시 작업 처리량을 결정합니다.  
- **Memory**: 한 번에 처리할 수 있는 데이터 크기를 결정합니다.  
- **Disk I/O**: 디스크 입출력 속도를 결정합니다.  
- **Network Traffic**: 네트워크 전송 성능을 결정합니다.  
- **Price**: VM 사용 시 **시간당 비용**. 비용 절감이 중요할수록 비중을 높이세요.

## 출력 형식 (JSON만, **코드 펜스 없이**)
프롬프트 응답은 **JSON** 으로만, 다른 설명 없이 딱 한 번 아래 형태로 출력하세요:

{{
  "cpu": 0.20,
  "memory": 0.20,
  "disk": 0.20,
  "traffic": 0.20,
  "price": 0.20
}}

    사용자 입력:
    "{user_text}"
"""

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )

    # 1) 원본 응답
    reply = response.choices[0].message.content

    # 2) 코드 펜스나 ```json 태그 제거
    cleaned = reply.strip()
    for fence in ("```json", "```"):
        cleaned = cleaned.replace(fence, "")
    cleaned = cleaned.strip()

    print(f"🔥 GPT raw reply:\n{reply}")
    print(f"✅ cleaned for JSON parsing:\n{cleaned}")

    # 3) JSON 로드
    try:
        weights = json.loads(cleaned)
        return weights
    except json.JSONDecodeError:
        print("⚠️ JSON 파싱 실패! GPT 응답:", cleaned)
        return {}
    
    # 4) intent 판단 프롬프트 추가
    intent_prompt = f"""
다음 사용자의 문장을 읽고, 사용자는 현재 클라우드 VM 인스턴스를 업그레이드하고 싶은지, 다운그레이드하고 싶은지, 그대로 유지하고 싶은지 판단해 주세요.

- '고사양은 필요 없어요' → 다운그레이드
- '딥러닝 돌릴 거예요' → 업그레이드
- '비슷한 성능이면 돼요' → 유지
- 'CPU 성능이 중요해요' → 판단 불가 (모호함)

네 가지 중에서 정확히 하나를 답하세요:
'업그레이드', '다운그레이드', '유지', '모호함'

사용자 문장:
'{user_text}'
"""
    intent_response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": intent_prompt}],
        temperature=0
    )
    intent_reply = intent_response.choices[0].message.content.strip()

    if "업그레이드" in intent_reply:
        weights["_intent"] = "upgrade"
    elif "다운그레이드" in intent_reply:
        weights["_intent"] = "downgrade"
    elif "유지" in intent_reply:
        weights["_intent"] = "same"
    else:
        weights["_intent"] = "unknown"
    


    

### 2. `recommend_top_k_instances` 함수에 **price** 가중치 반영


# gradio_instance_recommender.py

import openai
import os
import json
import joblib
import pandas as pd
from instances import aws_vm_instances, gcp_vm_instances, azure_vm_instances
openai.api_key = os.getenv("OPENAI_API_KEY")

# ─────────────────────────────────────────────────────────────────────────────
# 1) XGBoost 모델이 저장된 디렉토리
MODEL_DIR = "models"

# 2) 학습 시 사용한 feature-타겟 맵 (생략)

# 3) VM 인스턴스 통합 목록 & CSP 태깅 & 필드명 통일
for inst in aws_vm_instances:
    inst["csp"]     = "AWS"
for inst in gcp_vm_instances:
    inst["csp"]     = "GCP"
for inst in azure_vm_instances:
    inst["csp"]     = "Azure"

total_instances = aws_vm_instances + gcp_vm_instances + azure_vm_instances
# disk_io, traffic 키도 미리 통일해 두면 편합니다.
for inst in total_instances:
    inst["disk_io"] = inst.get("disk_io", 0)
    inst["traffic"] = inst.get("max_network", 0)
# ─────────────────────────────────────────────────────────────────────────────

import pandas as pd

def recommend_top_k_instances(predicted_metrics,
                              instances=total_instances,
                              weights=None,
                              k=5,
                              eps=1e-6):
    """
    추천할 인스턴스 목록에서 예측된 피크 부하에 가장 '딱 맞는' Top-K를 반환합니다.
    perf_score는 과소/과대 스펙일수록 100점 이하로 자동 하락하도록 대칭 비율을 사용합니다.

    단, 이때 예측값에 비해 사용자의 요구사항이 과도하거나 과소하면 그거에 따라 추천을 합니다.
    예를 들어 현재 사용 중인 인스턴스(t2.micro)가 저사양이지만, 채팅에 '업그레이드, 고사양, 대규모' 등과 같은
    과도한 요구사항을 입력하면 그에 맞춰 추천해야 합니다. (x5.large 같은 인스턴스) 반대의 경우도 마찬가지입니다.
    '다운그레이드, 저사양, 소규모'와 같은 예측값에 비해 과소한 요구사항이 들어오면 이를 기반으로 추천해야 합니다.
    이건 예외사항이므로 모든 때에 적용해선 안 됩니다.
    예를 들어 단순히 'CPU 성능이 중요해요.', '간단한 머신러닝 학습시킬 거예요.' 같은 말을 하는 경우에는 기존 예측값을 기반으로 추천해야 합니다.

    또한 사용자가 아무것도 입력하지 않은 경우(ex. 식당 추천, 공백 입력, 아무것도 입력하지 않음) 아무것도 분석하지 말고,
    무조건 '클라우드 인스턴스 추천 시스템입니다. 무엇이든 말씀해 주세요.' 라고만 답변하세요.
    """

    # 기본 가중치
    if weights is None:
        weights = {
            "cpu":    0.20,
            "memory": 0.20,
            "disk":   0.20,
            "traffic":0.20,
            "price":  0.20
        }

    # 가격 정규화용 최소/최대
    prices = [inst.get("price_per_hour", eps) for inst in instances]
    min_p, max_p = min(prices), max(prices)

    results = []
    for inst in instances:
        # 1) 성능 가중합 (0~1)
        weighted_perf = 0.0
        sum_perf_w   = 0.0
        for key in ("cpu", "memory", "disk", "traffic"):
            if key not in predicted_metrics:
                continue
            w = weights.get(key, 0.0)
            sum_perf_w += w

            # 실제 인스턴스 스펙 vs 예측 요구량
            inst_val = inst.get("disk_io" if key == "disk" else key, 0.0) + eps
            pred_req = predicted_metrics[key] + eps

            # 대칭 비율: 1이 '딱 맞춤', 클수록 1/ratio, 작을수록 ratio
            ratio    = inst_val / pred_req
            comp_norm = ratio if ratio <= 1 else 1 / ratio

            weighted_perf += w * comp_norm

        perf_norm = weighted_perf / sum_perf_w if sum_perf_w > 0 else 0.0

        # 2) 가격 정규화 (0~1)
        raw_price  = 1 - (inst.get("price_per_hour", eps) - min_p) / (max_p - min_p) \
                     if max_p > min_p else 1.0
        price_norm = max(raw_price, 0.0)

        # 3) 100점 환산
        perf_score  = perf_norm  * 100
        price_score = price_norm * 100

        # 4) 최종 가중합 (price 가중치가 높을수록 price_score 비중↑)
        w_price     = weights.get("price", 0.0)
        total_score = (1 - w_price) * perf_score + w_price * price_score

        results.append({
            "csp":            inst.get("csp",              "-"),
            "instance":       inst.get("name",             "-"),
            "cpu":            inst.get("cpu",              "-"),
            "memory":         inst.get("memory",           "-"),
            "disk_io":        inst.get("disk_io",          "-"),
            "traffic":        inst.get("traffic",          "-"),
            "price_per_hour": inst.get("price_per_hour",   eps),
            "perf_score":     round(perf_score,   2),
            "price_score":    round(price_score,  2),
            "score":          round(total_score,  2),
        })

    intent = weights.get("_intent", None)

    # 예외 1: 의미 없는 입력 (예: '.')
    if intent == "ignore":
        return pd.DataFrame([{
            "csp": "-", "instance": "-",
            "perf_score": 0, "price_score": 0, "score": 0
        }])

    # 예외 2: 의도적 업그레이드 요청 → 고성능 기준 정렬
    if intent == "upgrade":
        df = pd.DataFrame(results).sort_values(
            by=["perf_score", "score"], ascending=[False, False]
        ).head(k)
        return df[["csp", "instance", "perf_score", "price_score", "score"]]

    # 예외 3: 의도적 다운그레이드 요청 → 현재 인스턴스보다 낮은 애들만
    if intent == "downgrade":
        current = [i for i in instances if i.get("name") == weights.get("_current_instance")]
        if current:
            cur_cpu = current[0].get("cpu", 0)
            cur_mem = current[0].get("memory", 0)
            results = [
                r for r in results
                if r["cpu"] <= cur_cpu and r["memory"] <= cur_mem
            ]
        df = pd.DataFrame(results).sort_values("score", ascending=False).head(k)
        return df[["csp", "instance", "perf_score", "price_score", "score"]]
    
    # 예외 4: 모호한 요청 → 필터링 없이 기존처럼 예측값 기반 추천
    if weights.get("_intent") == "unknown":
        pass

    # 기본 추천 로직
    df = pd.DataFrame(results).sort_values("score", ascending=False).head(k)
    return df[["csp", "instance", "perf_score", "price_score", "score"]]



def calculate_instance_score(predicted_metrics,
                             instance_name,
                             instances,
                             weights=None,
                             eps=1e-6):
    """
    predicted_metrics: {'cpu':…, 'memory':…, 'disk':…, 'traffic':…}
    instance_name: 추천할 인스턴스의 name (예: 'e2-micro')
    instances: 전체 인스턴스 리스트 (aws_vm_instances + gcp_vm_instances + …)
    weights: {'cpu':…, 'memory':…, 'disk':…, 'traffic':…, 'price':…}
    returns: (perf_score (0–100), price_score (0–100), total_score (0–100))
    """
    # 1) 기본 가중치
    if weights is None:
        weights = {
            "cpu":     0.20,
            "memory":  0.20,
            "disk":    0.20,
            "traffic": 0.20,
            "price":   0.20
        }

    # 2) 가격 정규화를 위한 min/max 산출
    prices = [inst.get("price_per_hour", eps) for inst in instances]
    min_p, max_p = min(prices), max(prices)

    # 3) 대상 인스턴스 dict 찾기
    inst = next((i for i in instances if i.get("name") == instance_name), None)
    if inst is None:
        raise ValueError(f"인스턴스 '{instance_name}'를 찾을 수 없습니다.")

    # 4) 성능 점수 계산 (대칭 비율 → 0~1)
    weighted_perf = 0.0
    sum_perf_w   = 0.0
    for key in ("cpu", "memory", "disk", "traffic"):
        if key not in predicted_metrics:
            continue
        w = weights.get(key, 0.0)
        sum_perf_w += w

        # inst 필드명 매핑
        inst_val = inst.get("disk_io" if key == "disk" else key, 0.0) + eps
        pred_req = predicted_metrics[key] + eps

        ratio    = inst_val / pred_req
        comp_norm = ratio if ratio <= 1 else 1 / ratio

        weighted_perf += w * comp_norm

    perf_norm = weighted_perf / sum_perf_w if sum_perf_w > 0 else 0.0

    # 5) 가격 점수 계산 (0~1)
    w_price = weights.get("price", 0.0)
    price   = inst.get("price_per_hour", eps)
    if max_p > min_p:
        price_norm = 1.0 - (price - min_p) / (max_p - min_p)
    else:
        price_norm = 1.0
    price_norm = max(price_norm, 0.0)

    # 6) 100점 만점 환산 및 최종 가중합
    perf_score  = perf_norm  * 100
    price_score = price_norm * 100
    total_score = (1 - w_price) * perf_score + w_price * price_score

    return round(perf_score, 2), round(price_score, 2), round(total_score, 2)



# ─────────────────────────────────────────────────────────────────────────────
# 실행 예시
if __name__ == "__main__":
    user_id="e2-micro"
    sample_json = "data/vm_peak_e2-micro.json"
    # 1) 피크 예측
    preds = predict_peaks_from_json(sample_json, seq_len=36)
    print("예측된 피크 메트릭:", preds)

    # 2) 사용자 선호 가중치 추출 (선택)
    weights = extract_weights_from_text("다 필요없고 cpu만 중요해요요")
    
    # 3) 해당 인스턴스 스코어 계산
    score = calculate_instance_score(preds, user_id)
    print(f"\n== {user_id} 스코어: {score} ==")

    # 4) 상위 5개 VM 추천
    df_top5 = recommend_top_k_instances(preds, k=5)
    print("\n=== Top-5 VM 추천 ===")
    print(df_top5.to_string(index=False))
