import sys
from unittest.mock import MagicMock

from llm_eval_ci.config import load_config
from llm_eval_ci.graders import build_grader
from llm_eval_ci.models import GoldenItem


def test_openai_judge_endpoint(tmp_path, monkeypatch):
    config = tmp_path / "eval.yaml"
    config.write_text("""\
golden: cases.jsonl
judge: openai
judge_model: team/model-v2
graders:
  - type: llm_judge
    params:
      base_url: http://localhost:8000/v1
""", encoding="utf-8")
    cfg = load_config(str(config))
    sdk = MagicMock()
    create = sdk.OpenAI.return_value.chat.completions.create
    create.return_value.choices[0].message.content = '{"score": 0.9, "rationale": "ok"}'
    monkeypatch.setitem(sys.modules, "openai", sdk)
    monkeypatch.setenv("OPENAI_API_KEY", "stub-a")
    monkeypatch.delenv("LLM_EVAL_CI_JUDGE_API_KEY", raising=False)
    item = GoldenItem(id="1", input="Question")
    grader = build_grader(cfg.graders[0], cfg.judge, cfg.judge_model)
    assert grader.grade(item, "Answer").score == 0.9
    sdk.OpenAI.assert_called_once_with(base_url="http://localhost:8000/v1", api_key="local")
    assert create.call_args.kwargs["model"] == "team/model-v2"

    monkeypatch.setenv("LLM_EVAL_CI_JUDGE_API_KEY", "stub-b")
    grader.grade(item, "Answer")
    sdk.OpenAI.assert_called_with(base_url="http://localhost:8000/v1", api_key="stub-b")

    cfg.graders[0].params.clear()
    build_grader(cfg.graders[0], "openai").grade(item, "Answer")
    sdk.OpenAI.assert_called_with(api_key="stub-a")


def test_heuristic_ignores_endpoint(monkeypatch):
    from llm_eval_ci.graders.llm_judge import LLMJudgeGrader

    sdk = MagicMock()
    monkeypatch.setitem(sys.modules, "openai", sdk)
    grader = LLMJudgeGrader(base_url="http://localhost:8000/v1")
    grader.grade(GoldenItem(id="1", input="Question"), "Answer")
    sdk.OpenAI.assert_not_called()
