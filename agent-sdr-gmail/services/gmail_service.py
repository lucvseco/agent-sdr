"""Gmail API integration — sends emails via OAuth 2.0 user credentials."""

from __future__ import annotations

import base64
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

import config

logger = logging.getLogger(__name__)

_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


class GmailService:
    def __init__(self) -> None:
        self._service = self._build_service()
        logger.info("GmailService autenticado como '%s'.", config.GMAIL_SENDER)

    # ── Setup ──────────────────────────────────────────────────────────────────

    def _build_service(self):
        creds = self._resolve_credentials()
        return build("gmail", "v1", credentials=creds)

    def _resolve_credentials(self) -> Credentials:
        """
        Load credentials from token file when available; otherwise run the
        OAuth consent flow and persist the resulting token for future runs.
        """
        token_path = Path(config.GMAIL_TOKEN_FILE)
        creds_path = Path(config.GMAIL_CREDENTIALS_FILE)
        creds: Credentials | None = None

        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), _SCOPES)
            logger.debug("Token carregado de '%s'.", token_path)

        if creds and creds.valid:
            return creds

        if creds and creds.expired and creds.refresh_token:
            logger.info("Token expirado — renovando automaticamente.")
            creds.refresh(Request())
        else:
            if not creds_path.exists():
                raise FileNotFoundError(
                    f"Credenciais OAuth não encontradas: {creds_path}\n"
                    "Passos:\n"
                    "  1. Google Cloud Console → APIs & Services → Credentials\n"
                    "  2. Create Credentials → OAuth 2.0 Client ID → Desktop app\n"
                    "  3. Baixe o JSON e salve como gmail_credentials.json\n"
                    "  4. Execute novamente — o browser abrirá para autorização."
                )
            logger.info(
                "Iniciando fluxo OAuth. O browser abrirá para autorização do Gmail."
            )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(creds_path), _SCOPES
            )
            creds = flow.run_local_server(port=0)
            logger.info("Autorização OAuth concluída.")

        token_path.write_text(creds.to_json(), encoding="utf-8")
        logger.info("Token salvo em '%s'.", token_path)
        return creds

    # ── Public API ─────────────────────────────────────────────────────────────

    def send_email(self, to: str, subject: str, body: str) -> str:
        """
        Send a plain-text email from GMAIL_SENDER to *to*.

        Returns the Gmail message ID on success.
        Raises HttpError on API failure.
        """
        if not config.GMAIL_SENDER:
            raise ValueError("GMAIL_SENDER não configurado no .env")

        raw_message = self._build_raw_message(
            sender=config.GMAIL_SENDER,
            to=to,
            subject=subject,
            body=body,
        )

        try:
            result = (
                self._service.users()
                .messages()
                .send(userId="me", body={"raw": raw_message})
                .execute()
            )
            message_id: str = result.get("id", "")
            logger.info(
                "Enviado → '%s' | subject='%s' | gmail_id='%s'.",
                to,
                subject,
                message_id,
            )
            return message_id
        except HttpError as exc:
            logger.error("Falha ao enviar para '%s': %s", to, exc)
            raise

    # ── Helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _build_raw_message(sender: str, to: str, subject: str, body: str) -> str:
        mime = MIMEMultipart("alternative")
        mime["From"] = sender
        mime["To"] = to
        mime["Subject"] = subject
        mime.attach(MIMEText(body, "plain", "utf-8"))
        return base64.urlsafe_b64encode(mime.as_bytes()).decode("utf-8")
