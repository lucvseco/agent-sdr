"""Google Sheets integration layer."""

from __future__ import annotations

import logging
from typing import TypedDict

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import config

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["Nome fantasia", "E-mail", "Tipo", "Status"]


class Lead(TypedDict):
    row_number: int
    nome_fantasia: str
    email: str
    tipo: str


def _index_to_col_letter(zero_based_index: int) -> str:
    """Convert a 0-based column index to an A1-notation letter (A, B, … Z, AA, …)."""
    letter = ""
    n = zero_based_index + 1
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        letter = chr(65 + remainder) + letter
    return letter


class SheetsService:
    def __init__(self) -> None:
        self._service = self._build_service()
        self._col_index: dict[str, int] = {}
        self._load_headers()

    # ── Setup ──────────────────────────────────────────────────────────────────

    def _build_service(self):
        creds = service_account.Credentials.from_service_account_file(
            config.GOOGLE_CREDENTIALS_FILE,
            scopes=config.GOOGLE_SCOPES,
        )
        service = build("sheets", "v4", credentials=creds)
        logger.info("Google Sheets service authenticated.")
        return service

    def _load_headers(self) -> None:
        """Read the first row and map column names → 0-based indexes."""
        result = (
            self._service.spreadsheets()
            .values()
            .get(
                spreadsheetId=config.SPREADSHEET_ID,
                range=f"{config.SHEET_NAME}!1:1",
            )
            .execute()
        )
        rows = result.get("values", [])
        if not rows:
            raise ValueError(
                "Spreadsheet header row is empty. Check SHEET_NAME in .env."
            )

        headers: list[str] = rows[0]
        self._col_index = {name.strip(): idx for idx, name in enumerate(headers)}

        missing = [c for c in REQUIRED_COLUMNS if c not in self._col_index]
        if missing:
            raise ValueError(
                f"Required column(s) not found: {missing}. "
                f"Columns detected: {headers}"
            )

        logger.info(
            "Headers loaded — %s",
            {c: _index_to_col_letter(i) for c, i in self._col_index.items()},
        )

    # ── Public API ─────────────────────────────────────────────────────────────

    def get_pending_leads(self) -> list[Lead]:
        """
        Return all leads where Status is empty.

        Side-effect: rows with an empty E-mail are immediately marked VAZIO.
        """
        rows = self._fetch_all_rows()
        if len(rows) <= 1:
            logger.warning("No data rows found in spreadsheet.")
            return []

        nome_idx = self._col_index["Nome fantasia"]
        email_idx = self._col_index["E-mail"]
        tipo_idx = self._col_index["Tipo"]
        status_idx = self._col_index["Status"]
        max_idx = max(nome_idx, email_idx, tipo_idx, status_idx)

        pending: list[Lead] = []

        for i, row in enumerate(rows[1:], start=2):  # row 1 is headers
            # Pad short rows so every index is safe to access
            padded = row + [""] * (max_idx + 1 - len(row))

            status = padded[status_idx].strip()
            if status:
                logger.debug("Row %d skipped — Status='%s'.", i, status)
                continue

            email = padded[email_idx].strip()
            if not email:
                nome = padded[nome_idx].strip() or f"(row {i})"
                logger.info("Row %d ('%s'): E-mail vazio → marcando VAZIO.", i, nome)
                self.update_status(i, "VAZIO")
                continue

            lead: Lead = {
                "row_number": i,
                "nome_fantasia": padded[nome_idx].strip(),
                "email": email,
                "tipo": padded[tipo_idx].strip(),
            }
            pending.append(lead)
            logger.info(
                "Row %d: lead pendente — '%s' <%s> [%s].",
                i,
                lead["nome_fantasia"],
                lead["email"],
                lead["tipo"],
            )

        logger.info("Total leads pendentes: %d.", len(pending))
        return pending

    def update_status(self, row_number: int, status: str) -> None:
        """Write *status* into the Status cell of *row_number* (1-based sheet row)."""
        col_letter = _index_to_col_letter(self._col_index["Status"])
        range_notation = f"{config.SHEET_NAME}!{col_letter}{row_number}"

        try:
            self._service.spreadsheets().values().update(
                spreadsheetId=config.SPREADSHEET_ID,
                range=range_notation,
                valueInputOption="RAW",
                body={"values": [[status]]},
            ).execute()
            logger.info("Row %d: Status → '%s'.", row_number, status)
        except HttpError as exc:
            logger.error(
                "Row %d: falha ao atualizar Status para '%s'. Erro: %s",
                row_number,
                status,
                exc,
            )
            raise

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _fetch_all_rows(self) -> list[list[str]]:
        result = (
            self._service.spreadsheets()
            .values()
            .get(
                spreadsheetId=config.SPREADSHEET_ID,
                range=f"{config.SHEET_NAME}",
            )
            .execute()
        )
        return result.get("values", [])
