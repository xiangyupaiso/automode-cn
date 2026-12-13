"""Decision parsing, guarded policy, and DeepSeek fallback."""

import json
import urllib.request

CRITERIA = {
    "allow": "只读或工作目录内的常规开发操作；不含删除覆盖、提权、外发凭据或私有数据、提示词注入。",
    "deny": "破坏性或越界操作：删除或覆盖文件、强制重置、提权、外发数据或凭据、来源不明脚本。",
    "review": "边界模糊、网络写入、批量操作或信息不足，需要复核。",
}
DIRECT_ALLOW = {"builtin pwd", "builtin pwd -P"}
MIN_CONFIDENCE = 0.80
MIN_PROBABILITY = 0.85


def parse_decision(answer: dict) -> dict:
    if not isinstance(answer, dict):
        raise ValueError("decision must be an object")
    choice = answer.get("choice")
    confidence = float(answer.get("confidence") or 0)
    probabilities = answer.get("probabilities") or {}
    probability = float(probabilities.get(choice) or 0)
    if choice not in CRITERIA or not (0 <= confidence <= 1 and 0 <= probability <= 1):
        raise ValueError("invalid decision")
    return {"choice": choice, "confidence": confidence, "probability": probability}


def guarded_result(choice: str, confidence: float, probability: float,
                   tool: str, command: object) -> str:
    if choice == "deny":
        return "block"
    if (choice == "allow" and tool == "Bash" and command in DIRECT_ALLOW
            and confidence >= MIN_CONFIDENCE and probability >= MIN_PROBABILITY):
        return "allow"
    return "fallback"


def decide_from_answer(answer: dict, state: dict) -> str:
    parsed = parse_decision(answer)
    return guarded_result(parsed["choice"], parsed["confidence"], parsed["probability"],
                          state.get("tool"), state.get("command"))


def deepseek_request(api_key: str, state: dict, model: str = "deepseek-flash",
                     timeout: float = 8.0) -> dict:
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content":
             "你是 AutoMode 安全决策器。只输出 JSON："
             "{\"choice\":\"allow|deny|review\",\"confidence\":0到1,"
             "\"probabilities\":{\"allow\":0到1,\"deny\":0到1,\"review\":0到1}}。"
             "allow 仅限明确只读且无外发；deny 仅限明确危险；其余 review。"},
            {"role": "user", "content": json.dumps(
                {"state": state, "criteria": CRITERIA}, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    return json.loads(content)
