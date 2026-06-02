import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.features.answer_enhancer import llm_log
from app.features.answer_enhancer.schemas import (
    AnswerEnhancementResult,
    AnswerEnhancerArtifact,
    EnrichedAnswerArtifact,
    EnhancementStyle,
)
from app.core.io_utils import write_json


logger = logging.getLogger(__name__)
NO_TIMEOUT = httpx.Timeout(timeout=None)


class AnswerEnhancerService:
    PROVIDER_MODEL_CATALOG: dict[str, list[str]] = {
        "openai": ["gpt-5.4", "gpt-5.4-mini", "gpt-5.4-nano", "gpt-5-nano-2025-08-07"],
        "gemini": [
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-2.0-flash-lite-001",
        ],
        "anthropic": ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest", "claude-3-5-haiku-20241022"],
        "ollama": ["qwen2.5:3b-instruct-q8_0", "qwen2.5:7b-instruct"],
    }

    def generate_json(
        self,
        *,
        provider: str,
        api_key: str,
        prompt: str,
        preferred_model: str | None = None,
    ) -> tuple[str, str]:
        return self._call_provider(
            provider=provider,
            api_key=api_key,
            prompt=prompt,
            preferred_model=preferred_model,
        )

    def enrich_answers(
        self,
        *,
        job_id: str,
        output_path,
        answers_job_id: str,
        provider: str,
        api_key: str,
        preferred_model: str | None,
        style: EnhancementStyle,
        session_context: dict[str, Any],
        answers: list[dict[str, Any]],
        bridge_context: dict[str, Any],
        knowledge_base_context: dict[str, Any],
        competency_questions_context: list[dict[str, Any]],
    ) -> AnswerEnhancementResult:
        if provider != "ollama" and not api_key.strip():
            artifact = AnswerEnhancerArtifact(
                job_id=job_id,
                created_at=datetime.now(timezone.utc),
                answers_job_id=answers_job_id,
                provider=provider,
                style=style,
                applied=False,
                available=False,
                notes=["LLM enhancer skipped because no API key is available in the current session."],
            )
            write_json(output_path, artifact.model_dump(mode="json"))
            return AnswerEnhancementResult(
                applied=False,
                available=False,
                provider=provider,
                style=style,
                artifact_path=str(output_path),
                notes=artifact.notes,
            )

        prompt = self._build_prompt(
            style=style,
            session_context=session_context,
            answers=answers,
            bridge_context=bridge_context,
            knowledge_base_context=knowledge_base_context,
            competency_questions_context=competency_questions_context,
        )

        notes: list[str] = [
            "The LLM enhancer is optional and does not replace the deterministic answers generated from artifacts.",
            "The enhancer is instructed to stay grounded in the upstream artifacts and not invent new evidence.",
        ]

        try:
            raw_payload, model_name = self._call_provider(
                provider=provider,
                api_key=api_key,
                prompt=prompt,
                preferred_model=preferred_model,
            )
            enriched_answers = self._parse_enriched_answers(raw_payload=raw_payload, style=style)
            artifact = AnswerEnhancerArtifact(
                job_id=job_id,
                created_at=datetime.now(timezone.utc),
                answers_job_id=answers_job_id,
                provider=provider,
                model=model_name,
                style=style,
                applied=True,
                available=True,
                notes=notes,
                answers=enriched_answers,
            )
            write_json(output_path, artifact.model_dump(mode="json"))
            return AnswerEnhancementResult(
                applied=True,
                available=True,
                provider=provider,
                model=model_name,
                style=style,
                artifact_path=str(output_path),
                notes=notes,
                answers=enriched_answers,
            )
        except Exception as error:
            error_message = str(error)
            notes.append(
                f"LLM enhancer was requested but not applied. The deterministic answers were preserved. Reason: {error_message}"
            )
            logger.warning("Answer enhancer failed for provider %s: %s", provider, error_message)
            artifact = AnswerEnhancerArtifact(
                job_id=job_id,
                created_at=datetime.now(timezone.utc),
                answers_job_id=answers_job_id,
                provider=provider,
                style=style,
                applied=False,
                available=True,
                notes=notes,
            )
            write_json(output_path, artifact.model_dump(mode="json"))
            return AnswerEnhancementResult(
                applied=False,
                available=True,
                provider=provider,
                style=style,
                artifact_path=str(output_path),
                notes=notes,
            )

    def _build_prompt(
        self,
        *,
        style: EnhancementStyle,
        session_context: dict[str, Any],
        answers: list[dict[str, Any]],
        bridge_context: dict[str, Any],
        knowledge_base_context: dict[str, Any],
        competency_questions_context: list[dict[str, Any]],
    ) -> str:
        payload = {
            "instruction": (
                "You are an answer enhancer. Rewrite deterministic framework answers in clearer natural language, "
                "explain the evidence in plain terms, suggest useful next questions, and stay strictly grounded "
                "in the provided artifacts. Do not invent evidence, clauses, contracts, or conclusions."
            ),
            "style": style,
            "output_contract": {
                "answers": [
                    {
                        "answer_id": "same as input",
                        "enhanced_answer": "human-readable rewrite",
                        "evidence_explanation": "plain-language explanation of why the evidence matters",
                        "suggested_next_questions": ["1 to 3 next questions"],
                        "artifact_summary": "optional short summary of the technical artifacts in natural language",
                    }
                ]
            },
            "session_context": session_context,
            "semantic_bridge_context": bridge_context,
            "knowledge_base_context": knowledge_base_context,
            "competency_questions_context": competency_questions_context,
            "answers": answers,
        }
        return json.dumps(payload, ensure_ascii=True)

    def list_models(self, provider: str) -> list[str]:
        return list(self.PROVIDER_MODEL_CATALOG.get(provider, []))

    def _resolve_candidate_models(self, provider: str, preferred_model: str | None) -> list[str]:
        catalog = self.list_models(provider)
        if preferred_model and preferred_model.strip():
            selected = preferred_model.strip()
            # Respect the user's explicit selection. Do not silently upgrade or downgrade
            # to a different model when a preferred model was chosen in the UI.
            return [selected]
        return catalog

    def _call_provider(
        self,
        *,
        provider: str,
        api_key: str,
        prompt: str,
        preferred_model: str | None = None,
    ) -> tuple[str, str]:
        t0 = time.monotonic()
        try:
            if provider == "openai":
                result = self._call_openai(
                    api_key=api_key,
                    prompt=prompt,
                    candidate_models=self._resolve_candidate_models(provider, preferred_model),
                )
            elif provider == "gemini":
                result = self._call_gemini(
                    api_key=api_key,
                    prompt=prompt,
                    candidate_models=self._resolve_candidate_models(provider, preferred_model),
                )
            elif provider == "anthropic":
                result = self._call_anthropic(
                    api_key=api_key,
                    prompt=prompt,
                    candidate_models=self._resolve_candidate_models(provider, preferred_model),
                )
            elif provider == "ollama":
                result = self._call_ollama(
                    prompt=prompt,
                    candidate_models=self._resolve_candidate_models(provider, preferred_model),
                )
            else:
                raise ValueError(f"Unsupported provider '{provider}' for answer enhancement.")
            response_text, model_name = result
            llm_log.log_call(
                provider=provider,
                model=model_name,
                prompt=prompt,
                response=response_text,
                duration_ms=int((time.monotonic() - t0) * 1000),
                status="ok",
            )
            return result
        except Exception as exc:
            llm_log.log_call(
                provider=provider,
                model=preferred_model or "",
                prompt=prompt,
                response=None,
                duration_ms=int((time.monotonic() - t0) * 1000),
                status="error",
                error=str(exc),
            )
            raise

    def _call_openai(
        self,
        *,
        api_key: str,
        prompt: str,
        candidate_models: list[str],
    ) -> tuple[str, str]:
        errors: list[str] = []
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        for model in candidate_models:
            response = httpx.post(
                "https://api.openai.com/v1/responses",
                headers=headers,
                json={
                    "model": model,
                    "input": prompt,
                    "text": {"format": {"type": "json_object"}},
                },
                timeout=NO_TIMEOUT,
            )
            if response.is_success:
                payload = response.json()
                content = payload.get("output_text") or self._extract_openai_output_text(payload)
                if not content:
                    errors.append(f"Model {model} returned success without usable text output.")
                    continue
                return content, model

            error_text = self._truncate_response_text(response.text)
            errors.append(f"Model {model} returned HTTP {response.status_code}: {error_text}")

        raise ValueError(" ; ".join(errors) if errors else "OpenAI enhancement call failed.")

    def _extract_openai_output_text(self, payload: dict[str, Any]) -> str:
        fragments: list[str] = []
        for item in payload.get("output", []):
            for content in item.get("content", []):
                text = content.get("text")
                if isinstance(text, str) and text.strip():
                    fragments.append(text)
        return "\n".join(fragments).strip()

    def _call_gemini(
        self,
        *,
        api_key: str,
        prompt: str,
        candidate_models: list[str],
    ) -> tuple[str, str]:
        errors: list[str] = []
        headers = {"Content-Type": "application/json"}
        for model in candidate_models:
            response = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers=headers,
                params={"key": api_key},
                json={
                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                    "contents": [{"parts": [{"text": prompt}]}],
                },
                timeout=NO_TIMEOUT,
            )
            if response.is_success:
                payload = response.json()
                content = payload["candidates"][0]["content"]["parts"][0]["text"]
                return content, model
            errors.append(
                f"Model {model} returned HTTP {response.status_code}: {self._truncate_response_text(response.text)}"
            )
        raise ValueError(" ; ".join(errors) if errors else "Gemini enhancement call failed.")

    def _call_anthropic(
        self,
        *,
        api_key: str,
        prompt: str,
        candidate_models: list[str],
    ) -> tuple[str, str]:
        errors: list[str] = []
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        for model in candidate_models:
            response = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json={
                    "model": model,
                    "max_tokens": 1400,
                    "temperature": 0.2,
                    "system": (
                        "Return valid JSON only. Stay grounded in the provided artifacts. "
                        "Do not invent evidence or change the underlying answer status."
                    ),
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=NO_TIMEOUT,
            )
            if response.is_success:
                payload = response.json()
                content = payload["content"][0]["text"]
                return content, model
            errors.append(
                f"Model {model} returned HTTP {response.status_code}: {self._truncate_response_text(response.text)}"
            )
        raise ValueError(" ; ".join(errors) if errors else "Anthropic enhancement call failed.")

    def _call_ollama(
        self,
        *,
        prompt: str,
        candidate_models: list[str],
    ) -> tuple[str, str]:
        errors: list[str] = []
        base_url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
        models = candidate_models or [os.getenv("OLLAMA_MODEL", "qwen2.5:3b-instruct-q8_0")]
        headers = {"Content-Type": "application/json"}

        for model in models:
            response = httpx.post(
                f"{base_url}/api/generate",
                headers=headers,
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.2},
                },
                timeout=NO_TIMEOUT,
            )
            if response.is_success:
                payload = response.json()
                content = str(payload.get("response", "")).strip()
                if content:
                    return content, model
                errors.append(f"Model {model} returned success without usable text output.")
                continue
            errors.append(
                f"Model {model} returned HTTP {response.status_code}: {self._truncate_response_text(response.text)}"
            )

        raise ValueError(" ; ".join(errors) if errors else "Ollama enhancement call failed.")

    def _parse_enriched_answers(
        self,
        *,
        raw_payload: str,
        style: EnhancementStyle,
    ) -> list[EnrichedAnswerArtifact]:
        normalized = raw_payload.strip()
        if normalized.startswith("```"):
            normalized = normalized.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        parsed = json.loads(normalized)
        items = parsed.get("answers", [])
        if not items:
            raise ValueError("The enhancer response did not contain any enriched answers.")
        return [
            EnrichedAnswerArtifact(
                answer_id=item["answer_id"],
                style=style,
                enhanced_answer=item["enhanced_answer"],
                evidence_explanation=item["evidence_explanation"],
                suggested_next_questions=item.get("suggested_next_questions", []),
                artifact_summary=item.get("artifact_summary"),
            )
            for item in items
        ]

    def _truncate_response_text(self, text: str, limit: int = 320) -> str:
        normalized = " ".join(text.split())
        if len(normalized) <= limit:
            return normalized
        return f"{normalized[:limit]}..."
