"""Email generation via OpenAI."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TypedDict

from openai import OpenAI

import config

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

_TIPO_TO_FILE: dict[str, str] = {
    "hospitalar": "hospitalar.txt",
    "industrial": "industrial.txt",
}


class EmailContent(TypedDict):
    subject: str
    body: str


class LLMService:
    def __init__(self) -> None:
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY não configurada no .env")
        self._client = OpenAI(api_key=config.OPENAI_API_KEY)
        self._model = config.OPENAI_MODEL
        logger.info("LLMService inicializado (model=%s).", self._model)

    # ── Public ─────────────────────────────────────────────────────────────────

    def generate_email(self, nome: str, tipo: str) -> EmailContent:
        """Return subject + body for *nome* based on their *tipo*."""
        prompt = self._build_prompt(nome, tipo)

        logger.info("Gerando email para '%s' [%s].", nome, tipo)

        response = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.85,
            max_tokens=700,
        )

        raw = response.choices[0].message.content or ""
        logger.debug("Resposta bruta do LLM:\n%s", raw)

        result = self._parse(raw, nome, tipo)

        word_count = len(result["body"].split())
        logger.info(
            "Email gerado para '%s' — assunto='%s' | palavras=%d.",
            nome,
            result["subject"],
            word_count,
        )
        if not (80 <= word_count <= 140):
            logger.warning(
                "Corpo fora do intervalo 80-140 palavras (atual: %d) para '%s'.",
                word_count,
                nome,
            )

        return result

    # ── Internal ───────────────────────────────────────────────────────────────

    def _build_prompt(self, nome: str, tipo: str) -> str:
        key = tipo.strip().lower()
        filename = _TIPO_TO_FILE.get(key)
        if not filename:
            raise ValueError(
                f"Tipo '{tipo}' não reconhecido. "
                f"Tipos válidos: {[t.capitalize() for t in _TIPO_TO_FILE]}"
            )

        path = PROMPTS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de prompt não encontrado: {path}")

        template = path.read_text(encoding="utf-8")
        return template.replace("{{nome}}", nome)

    @staticmethod
    def _parse(raw: str, nome: str, tipo: str) -> EmailContent:
        """
        Parse the LLM output into subject and body.

        Expected format (case-insensitive):
            ASSUNTO:
            <subject line>

            CORPO:
            <body paragraphs>
        """
        subject: str = ""
        body_lines: list[str] = []
        section: str | None = None

        for line in raw.splitlines():
            stripped = line.strip()
            upper = stripped.upper()

            if upper.startswith("ASSUNTO:"):
                section = "subject"
                inline = stripped[len("ASSUNTO:"):].strip()
                if inline:
                    subject = inline
                continue

            if upper.startswith("CORPO:"):
                section = "body"
                inline = stripped[len("CORPO:"):].strip()
                if inline:
                    body_lines.append(inline)
                continue

            if section == "subject" and not subject and stripped:
                subject = stripped
            elif section == "body":
                body_lines.append(line)

        body = "\n".join(body_lines).strip()

        if not subject or not body:
            logger.error(
                "Falha ao parsear resposta do LLM para '%s' [%s]:\n%s",
                nome,
                tipo,
                raw,
            )
            raise ValueError(
                "A resposta do LLM não seguiu o formato esperado "
                "(ASSUNTO: / CORPO:).\n"
                f"Resposta recebida:\n{raw}"
            )

        return {"subject": subject, "body": body}
