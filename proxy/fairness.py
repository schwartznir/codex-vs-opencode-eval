"""LiteLLM proxy hooks that make the provider request identical in shape for every harness.

normalize (pre-call hook)
  - drops reasoning knobs each harness sets its own way (`thinking`, `reasoning_effort`,
    `reasoning`, `temperature`, `top_p`) so neither harness gets a different setting;
  - sets the deployment's thinking switch (extra_body) and the output budget from
    proxy/models.yaml, the same for both harnesses.
fidelity log (success/failure callbacks)
  - one JSON line per provider call in $FAIRNESS_LOG (default ./proxy_calls.jsonl): which
    harness (from the route: /responses = Codex, /chat/completions = OpenCode/Goose), model,
    tools sent, whether earlier reasoning was carried back, reasoning in the reply, tokens,
    finish reason, HTTP errors. summarize_calls.py turns it into a per-arm table.
"""

import json
import os
import time
from pathlib import Path

import yaml
from litellm.integrations.custom_logger import CustomLogger

HERE = Path(__file__).resolve().parent
_SPEC = yaml.safe_load((HERE / "models.yaml").read_text())
# proxy model name -> {"max_tokens", "extra_body"} of the deployment it currently uses
MODELS = {
    name: {"max_tokens": m["max_tokens"],
           "extra_body": dict(_SPEC["deployments"][m["use"]].get("extra_body") or {})}
    for name, m in _SPEC["models"].items()
}
# judge name -> {"max_tokens", "reasoning_effort"}: the grader's own request is kept, except
# that the output budget is raised (thinking counts against it) and effort is pinned.
JUDGES = {name: j for name, j in (_SPEC.get("judges") or {}).items()}
LOG = Path(os.environ.get("FAIRNESS_LOG", "proxy_calls.jsonl"))
STRIP = ("thinking", "reasoning_effort", "reasoning", "temperature", "top_p")


def _write(rec: dict) -> None:
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


class Fairness(CustomLogger):
    async def async_pre_call_hook(self, user_api_key_dict, cache, data: dict, call_type):
        model = data.get("model")
        judge = JUDGES.get(model)
        if judge is not None:
            for k in ("temperature", "top_p", "top_k", "thinking", "max_completion_tokens"):
                data.pop(k, None)
            data["max_tokens"] = max(int(data.get("max_tokens") or 0), judge["max_tokens"])
            data["reasoning_effort"] = judge["reasoning_effort"]
            return data
        spec = MODELS.get(model)
        if spec is None:
            return data
        for k in STRIP:
            data.pop(k, None)
        extra = data.get("extra_body") or {}
        for k in STRIP:
            extra.pop(k, None)
        extra.pop("chat_template_kwargs", None)
        extra.update(json.loads(json.dumps(spec["extra_body"])))   # deep copy
        data["extra_body"] = extra
        data.pop("max_completion_tokens", None)
        if "responses" in str(call_type):      # Codex: Responses request, bridged to chat
            data.pop("max_tokens", None)
            data["max_output_tokens"] = spec["max_tokens"]
        else:
            data.pop("max_output_tokens", None)
            data["max_tokens"] = spec["max_tokens"]
        return data

    def _record(self, kwargs, response_obj, start_time, end_time, error=None):
        slo = kwargs.get("standard_logging_object") or {}
        aa = kwargs.get("additional_args") or {}
        body = aa.get("complete_input_dict") if isinstance(aa, dict) else None
        body = body if isinstance(body, dict) else {}       # what the provider actually got
        msgs = body.get("messages") or []
        names = [t.get("function", {}).get("name") or t.get("type") for t in body.get("tools") or [] if isinstance(t, dict)]
        assistant = [m for m in msgs if isinstance(m, dict) and m.get("role") == "assistant"]
        extra = body.get("extra_body") or {}
        headers = ((kwargs.get("litellm_params") or {}).get("metadata") or {}).get("headers") or {}
        ua = str(headers.get("user-agent") or headers.get("User-Agent") or "")
        rec = {
            "t": time.time(),
            "harness": ua.split("/")[0].split(" ")[0] or "unknown",   # codex_exec, opencode, goose...
            "user_agent": ua[:120],
            "route": (slo.get("metadata") or {}).get("user_api_key_request_route"),
            "call_type": kwargs.get("call_type"),
            "model": kwargs.get("model"),
            "n_messages": len(msgs),
            "n_assistant_turns": len(assistant),
            "assistant_turns_with_reasoning": sum(1 for m in assistant if m.get("reasoning_content")),
            "n_tool_results": sum(1 for m in msgs if isinstance(m, dict) and m.get("role") == "tool"),
            "n_tools": len(names),
            "tools": names,
            "max_tokens": body.get("max_tokens"),
            "settings": {k: body.get(k, extra.get(k)) for k in ("chat_template_kwargs", "thinking", "reasoning_effort")
                         if body.get(k, extra.get(k)) is not None},
            "latency_s": (end_time - start_time).total_seconds() if start_time and end_time else None,
        }
        if error is not None:
            rec.update({"error": str(error)[:500], "status": getattr(error, "status_code", None)})
        else:
            try:
                if getattr(response_obj, "choices", None):              # chat completion
                    msg = response_obj.choices[0].message
                    rec["finish_reason"] = response_obj.choices[0].finish_reason
                    rec["n_tool_calls"] = len(msg.tool_calls or [])
                    rec["reply_reasoning_chars"] = len(getattr(msg, "reasoning_content", None) or "")
                elif getattr(response_obj, "output", None) is not None:   # bridged Responses
                    items = [i if isinstance(i, dict) else i.model_dump() for i in response_obj.output]
                    rec["n_tool_calls"] = sum(1 for i in items if i.get("type") == "function_call")
                    rec["reply_reasoning_chars"] = sum(
                        len(c.get("text", "")) for i in items if i.get("type") == "reasoning"
                        for c in (i.get("content") or i.get("summary") or []) if isinstance(c, dict))
            except Exception as exc:  # logging must never break a run
                rec["parse_error"] = str(exc)[:200]
            rec.update({
                "prompt_tokens": slo.get("prompt_tokens"),
                "completion_tokens": slo.get("completion_tokens"),
                "reasoning_tokens": ((slo.get("metadata") or {}).get("usage_object") or {})
                                    .get("completion_tokens_details", {}) .get("reasoning_tokens")
                                    if isinstance((slo.get("metadata") or {}).get("usage_object"), dict) else None,
            })
        _write(rec)

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self._record(kwargs, response_obj, start_time, end_time)

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self._record(kwargs, response_obj, start_time, end_time, error=kwargs.get("exception"))


proxy_handler = Fairness()
