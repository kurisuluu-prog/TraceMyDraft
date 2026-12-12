"""Only this module may look up a provider credential. No raw credentials in CLI/API responses."""
import http.client
import json
import os
import re
import ssl

from common import Invalid, need

# Explicit HTTPS destinations. Never take an endpoint, key, redirect or proxy from a book.
PROFILES = {
    "kimi": ("api.moonshot.cn", "/v1/chat/completions"),
    "deepseek": ("api.deepseek.com", "/chat/completions"),
    "openai": ("api.openai.com", "/v1/chat/completions"),
    "gemini": ("generativelanguage.googleapis.com", "/v1beta/openai/chat/completions"),
    "glm": ("open.bigmodel.cn", "/api/paas/v4/chat/completions"),
    "ark-plan": ("ark.cn-beijing.volces.com", "/api/plan/v3/chat/completions"),
}
CREDENTIAL = re.compile(r"[A-Za-z0-9._~+/=-]{16,512}")
PRIVATE = re.compile(r"(?i)(?:(?<![A-Za-z0-9])(?:sk-|AIza|ark-)[A-Za-z0-9_.-]{10,}|"
                     r"(?<![A-Za-z0-9])Bearer\s+\S+|(?:密钥|密码|api[_ -]?key|access[_ -]?token|authorization)[\"']?\s*[:=：]\s*\S+|"
                     r"-----BEGIN [A-Z ]*PRIVATE KEY-----|[A-Za-z0-9_-]{40,}\.[A-Za-z0-9_.-]{8,})")


def protect(text):
    need(not PRIVATE.search(text), "内容疑似含凭据，请去除后重新提交。")


def validate_writer(spec):
    need(isinstance(spec, dict) and set(spec) == {"provider", "model", "max_tokens"},
         "云端代写仅接受 provider、model、max_tokens。")
    need(spec["provider"] in PROFILES, "未登记服务。禁止自定义接口和自动换服务。")
    need(isinstance(spec["model"], str) and re.fullmatch(r"[a-zA-Z0-9_.-]{2,100}", spec["model"]),
         "请指定服务中的模型名。")
    protect(spec["model"])
    need(type(spec["max_tokens"]) is int and 1 <= spec["max_tokens"] <= 32768, "生成上限须为 1 到 32768。")
    return dict(spec)


def confirm_provider(spec, quote):
    aliases = {"kimi": r"kimi|月之暗面|moonshot", "openai": r"gpt|openai",
               "deepseek": r"deep\s*seek|深度求索", "gemini": r"gemini|谷歌",
               "glm": r"glm|智谱", "ark-plan": r"方舟|ark[- ]?plan"}
    name="(?:"+aliases[spec["provider"]]+")"
    need(isinstance(quote, str) and re.search(name,quote,re.I),
         "云端批次需要能核对所选服务的作者原话。")
    need(not re.search(r"(?:不要|不能|别|不准|禁止|不用|取消|停用|不想|不得|避免)"
                       r"(?:再|去|让|调用|使用|用|向|发给|这次|继续|\s)*"+name,quote,re.I),
         "作者原话中包含停用或拒绝该服务的要求，不能据此发送。")


def get_key(provider):
    """Read only the explicit TraceMyDraft variable for this service, with no disk fallback."""
    need(provider in PROFILES, "未知服务。")
    name = "TRACEMYDRAFT_" + provider.upper().replace("-", "_") + "_API_KEY"
    token = os.environ.get(name, "")
    need(CREDENTIAL.fullmatch(token), f"请在本机为工具设置 {name}，并核对格式。请勿粘贴到聊天中。")
    if provider == "kimi":
        need(token.startswith("sk-") and not token.startswith("sk-kimi-"),
             "需要国内 Kimi 开放平台密钥，不能用编程套餐替代。")
    if provider in {"openai", "deepseek"}:
        need(token.startswith("sk-"), "服务密钥格式不符。")
    return token


def payload(spec, system, prompt):
    spec = validate_writer(spec)
    protect(prompt)
    provider = spec["provider"]
    result = {"model":spec["model"], "stream":False, "messages":[
        {"role":"system", "content":system}, {"role":"user", "content":prompt}]}
    cap = "max_completion_tokens" if provider in {"openai","kimi"} else "max_tokens"
    result[cap] = spec["max_tokens"]
    if provider=="deepseek" or (provider=="kimi" and spec["model"] in {"kimi-k2.5","kimi-k2.6"}):
        result["thinking"] = {"type":"disabled"}
    if provider=="openai":
        result["store"] = False
    return result


def parse(raw, secret):
    try:
        data = json.loads(raw)
        choice = data["choices"][0]
        finish = choice.get("finish_reason")
        need(finish=="stop","云端输出截断、被过滤或尚未完成，未提交草稿。不自动重试。")
        text = choice["message"]["content"]
        need(isinstance(text,str) and text.strip() and secret not in text and "<think" not in text.lower(),
             "云端没有返回可保存的纯正文。")
        protect(text)
        usage = data.get("usage") or {}
        usage = {k:v for k,v in usage.items() if k in {"prompt_tokens","completion_tokens","total_tokens"}
                 and type(v) is int and v>=0}
        model = data.get("model")
        if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}",model) or secret in model:
            model=None
        if model:
            protect(model)
        return {"text":text.strip().replace("\r\n","\n").replace("\r","\n"), "usage":usage, "reported_model":model}
    except (KeyError, TypeError, IndexError, AttributeError, json.JSONDecodeError, UnicodeError):
        raise Invalid("云端响应格式无效，未返回服务端原文。") from None


def request(spec, body, key):
    """One POST, no redirects, retries, tool calls, provider fallback, or verbose HTTP diagnostics."""
    host, path = PROFILES[spec["provider"]]
    raw=json.dumps(body,ensure_ascii=False).encode()
    need(key.encode() not in raw, "禁止在写作内容中包含凭据。")
    context=ssl.create_default_context()
    context.keylog_filename = None
    conn=http.client.HTTPSConnection(host, timeout=180, context=context)
    try:
        conn.request("POST",path,body=raw,headers={
            "Content-Type":"application/json","Authorization":"Bearer "+key,
            "Accept":"application/json","User-Agent":"TraceMyDraft/1.2.0-beta.1"})
        res=conn.getresponse()
        reasons={400:"模型或参数不可用",401:"密钥或区域不匹配",402:"额度不足",403:"无权限",
                 404:"模型或接口不可用",429:"额度或速率受限"}
        need(res.status==200,f"云端 HTTP {res.status}，{reasons.get(res.status,'请求未正常完成')}。未重试。")
        result=res.read(2_000_001)
        need(len(result)<=2_000_000, "云端响应过大。")
        return parse(result,key)
    except (OSError, http.client.HTTPException):
        raise Invalid("云端连接未完成，计费状态未知。不自动重试。") from None
    finally:
        conn.close()
