"""
SDR Outbound — orquestrador principal.

Fluxo por lead:
  1. Buscar leads pendentes na planilha (Status vazio).
  2. Email vazio → Status = VAZIO (feito dentro de SheetsService).
  3. Gerar email personalizado via OpenAI.
  4. Enviar via Gmail API.
  5. Sucesso → Status = ENVIADO.
  6. Qualquer erro → Status = ERRO + log detalhado.
  7. Delay aleatório entre envios.
  8. Continua para o próximo lead independentemente de erros.
"""

from __future__ import annotations

import random
import time
import traceback

import config
from services.gmail_service import GmailService
from services.llm_service import LLMService
from services.sheets_service import Lead, SheetsService

logger = config.setup_logging("main")


# ── Lead processor ─────────────────────────────────────────────────────────────

def process_lead(
    lead: Lead,
    sheets: SheetsService,
    llm: LLMService,
    gmail: GmailService,
) -> bool:
    """
    Process a single lead end-to-end.

    Returns True on success, False on any recoverable error.
    Updates the sheet Status in both cases.
    """
    row = lead["row_number"]
    nome = lead["nome_fantasia"]
    email = lead["email"]
    tipo = lead["tipo"]

    # ── Step 1: generate email ─────────────────────────────────────────────────
    try:
        content = llm.generate_email(nome=nome, tipo=tipo)
    except Exception as exc:
        _mark_error(sheets, row, nome, "geração de email", exc)
        return False

    # ── Step 2: send email ─────────────────────────────────────────────────────
    try:
        gmail.send_email(
            to=email,
            subject=content["subject"],
            body=content["body"],
        )
    except Exception as exc:
        _mark_error(sheets, row, nome, f"envio para '{email}'", exc)
        return False

    # ── Step 3: mark as sent ───────────────────────────────────────────────────
    try:
        sheets.update_status(row, "ENVIADO")
    except Exception as exc:
        # Email foi enviado mas não conseguiu atualizar a planilha.
        # Log como warning para revisão manual, não como ERRO no lead.
        logger.warning(
            "Row %d ('%s'): email enviado mas falha ao atualizar Status. "
            "Atualize manualmente para ENVIADO. Erro: %s",
            row,
            nome,
            exc,
        )

    logger.info("Row %d ('%s'): processado com sucesso.", row, nome)
    return True


def _mark_error(
    sheets: SheetsService, row: int, nome: str, step: str, exc: Exception
) -> None:
    logger.error(
        "Row %d ('%s'): erro em [%s] — %s: %s",
        row,
        nome,
        step,
        type(exc).__name__,
        exc,
    )
    try:
        sheets.update_status(row, "ERRO")
    except Exception as sheet_exc:
        logger.error(
            "Row %d: falha adicional ao gravar ERRO na planilha: %s", row, sheet_exc
        )


# ── Entry point ────────────────────────────────────────────────────────────────

def run() -> None:
    logger.info("═══ SDR Outbound iniciado ═══")

    # ── Init services ──────────────────────────────────────────────────────────
    try:
        sheets = SheetsService()
    except Exception as exc:
        logger.critical("Falha ao conectar com Google Sheets: %s", exc)
        raise SystemExit(1)

    try:
        llm = LLMService()
    except Exception as exc:
        logger.critical("Falha ao inicializar LLMService: %s", exc)
        raise SystemExit(1)

    try:
        gmail = GmailService()
    except Exception as exc:
        logger.critical("Falha ao autenticar Gmail: %s", exc)
        raise SystemExit(1)

    # ── Fetch leads ────────────────────────────────────────────────────────────
    try:
        leads = sheets.get_pending_leads()
    except Exception as exc:
        logger.critical("Falha ao buscar leads: %s", exc)
        raise SystemExit(1)

    if not leads:
        logger.info("Nenhum lead pendente encontrado. Encerrando.")
        return

    total = len(leads)
    sent = 0
    errors = 0

    logger.info("Leads pendentes: %d. Iniciando processamento.", total)

    # ── Process each lead ──────────────────────────────────────────────────────
    for idx, lead in enumerate(leads, start=1):
        logger.info(
            "── Lead %d/%d | row=%d | '%s' <%s> [%s] ──",
            idx,
            total,
            lead["row_number"],
            lead["nome_fantasia"],
            lead["email"],
            lead["tipo"],
        )

        try:
            success = process_lead(lead, sheets, llm, gmail)
        except Exception:
            # Safety net: process_lead already handles its exceptions internally,
            # but this catches anything truly unexpected without stopping the loop.
            logger.error(
                "Row %d: erro inesperado:\n%s",
                lead["row_number"],
                traceback.format_exc(),
            )
            errors += 1
            success = False

        if success:
            sent += 1
        else:
            errors += 1

        # Delay between sends — skip after the last lead
        if idx < total:
            delay = random.randint(config.DELAY_MIN, config.DELAY_MAX)
            logger.info(
                "Aguardando %ds antes do próximo envio (%d/%d restantes)...",
                delay,
                total - idx,
                total,
            )
            time.sleep(delay)

    # ── Summary ────────────────────────────────────────────────────────────────
    logger.info(
        "═══ SDR Outbound finalizado | total=%d | enviados=%d | erros=%d ═══",
        total,
        sent,
        errors,
    )


if __name__ == "__main__":
    run()
