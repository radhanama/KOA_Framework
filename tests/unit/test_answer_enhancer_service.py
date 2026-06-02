from koa.features.answer_enhancer.service import AnswerEnhancerService


def test_preferred_model_is_respected_without_silent_fallback() -> None:
    service = AnswerEnhancerService()

    candidate_models = service._resolve_candidate_models("openai", "gpt-5.4-nano")

    assert candidate_models == ["gpt-5.4-nano"]


def test_catalog_is_used_when_no_preferred_model_is_provided() -> None:
    service = AnswerEnhancerService()

    candidate_models = service._resolve_candidate_models("openai", None)

    assert candidate_models[:3] == ["gpt-5.4", "gpt-5.4-mini", "gpt-5.4-nano"]
