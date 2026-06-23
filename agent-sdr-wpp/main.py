import csv
import logging
import os
import re
from datetime import datetime
from pathlib import Path

import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials

from services.whatsapp_service import send_whatsapp_message

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)

_log_date = datetime.now().strftime("%Y%m%d")
_log_file = LOGS_DIR / f"whatsapp_{_log_date}.log"
_csv_file = LOGS_DIR / f"whatsapp_{_log_date}.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(_log_file, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

_CSV_HEADERS = ["data", "telefone", "nome_fantasia", "tipo", "status", "erro"]

def _init_csv() -> None:
    if not _csv_file.exists():
        with open(_csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=_CSV_HEADERS)
            writer.writeheader()

def _log_csv(nome: str, telefone: str, tipo: str, status: str, erro: str = "") -> None:
    with open(_csv_file, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=_CSV_HEADERS)
        writer.writerow({
            "data": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "telefone": telefone,
            "nome_fantasia": nome,
            "tipo": tipo,
            "status": status,
            "erro": erro,
        })

# ---------------------------------------------------------------------------
# Google Sheets
# ---------------------------------------------------------------------------

_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

_COL_NOME = "Nome fantasia"
_COL_TELEFONE = "Telefone"
_COL_TIPO = "Tipo"
_COL_STATUS = "Status WhatsApp"


def _get_sheet() -> gspread.Worksheet:
    credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE")
    spreadsheet_id = os.getenv("GOOGLE_SPREADSHEET_ID")

    if not credentials_file:
        raise ValueError("GOOGLE_CREDENTIALS_FILE não definido no .env")
    if not spreadsheet_id:
        raise ValueError("GOOGLE_SPREADSHEET_ID não definido no .env")

    creds = Credentials.from_service_account_file(credentials_file, scopes=_SCOPES)
    client = gspread.authorize(creds)
    return client.open_by_key(spreadsheet_id).sheet1


# ---------------------------------------------------------------------------
# Phone formatting
# ---------------------------------------------------------------------------

def _format_phone(raw: str) -> str:
    """Normaliza número para E.164 sem o '+' (ex: 5511999999999)."""
    digits = re.sub(r"\D", "", raw)
    if not digits.startswith("55") and len(digits) <= 11:
        digits = "55" + digits
    return digits


# ---------------------------------------------------------------------------
# Message generation
# ---------------------------------------------------------------------------

_MSG_HOSPITALAR = (
    "Olá, {nome}! Somos especialistas em software para lavanderias hospitalares. "
    "Com nossa solução, você garante rastreabilidade completa dos enxovais, controle "
    "operacional rigoroso e faturamento automatizado — tudo em conformidade com normas "
    "hospitalares. Reduzimos retrabalho e eliminamos planilhas manuais. "
    "Posso mostrar como otimizar sua operação?"
)

_MSG_INDUSTRIAL = (
    "Olá, {nome}! Temos um software especializado para lavanderias industriais. "
    "Com ele, você aumenta a produtividade, controla toda a operação em tempo real, "
    "automatiza o faturamento e acompanha indicadores de crescimento. "
    "Menos planilhas, mais resultado. "
    "Quer ver como podemos ajudar sua lavanderia a crescer com mais controle?"
)

_MSG_GENERICA = (
    "Olá, {nome}! Conheça nosso software especializado para lavanderias. "
    "Com ele, você tem mais organização, controle da produção, faturamento automático "
    "e menos retrabalho. Substituímos planilhas por indicadores reais. "
    "Posso mostrar como podemos ajudar sua operação?"
)


def _generate_message(nome: str, tipo: str) -> str:
    tipo_lower = tipo.strip().lower()
    if tipo_lower == "hospitalar":
        template = _MSG_HOSPITALAR
    elif tipo_lower == "industrial":
        template = _MSG_INDUSTRIAL
    else:
        template = _MSG_GENERICA
    return template.format(nome=nome)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    _init_csv()
    logger.info("Iniciando processamento da planilha...")

    sheet = _get_sheet()
    headers = sheet.row_values(1)

    try:
        col_nome = headers.index(_COL_NOME) + 1
        col_telefone = headers.index(_COL_TELEFONE) + 1
        col_tipo = headers.index(_COL_TIPO) + 1
        col_status = headers.index(_COL_STATUS) + 1
    except ValueError as e:
        logger.error("Coluna não encontrada na planilha: %s", e)
        raise

    records = sheet.get_all_records()
    total = len(records)
    logger.info("Total de linhas encontradas: %d", total)

    for i, record in enumerate(records, start=2):  # linha 2 = primeira linha de dados
        nome = str(record.get(_COL_NOME, "")).strip()
        telefone = str(record.get(_COL_TELEFONE, "")).strip()
        tipo = str(record.get(_COL_TIPO, "")).strip()
        status = str(record.get(_COL_STATUS, "")).strip()

        if status:
            logger.info("Linha %d (%s): já processada (%s). Ignorando.", i, nome, status)
            continue

        if not telefone or telefone == "0":
            logger.warning("Linha %d (%s): telefone vazio. Marcando como VAZIO.", i, nome)
            sheet.update_cell(i, col_status, "VAZIO")
            _log_csv(nome, telefone, tipo, "VAZIO")
            continue

        try:
            phone_fmt = _format_phone(telefone)
            message = _generate_message(nome, tipo)

            logger.info("Linha %d (%s | %s): enviando para %s...", i, nome, tipo, phone_fmt)
            sheet.update_cell(i, col_status, "ENVIANDO")
            send_whatsapp_message(phone_fmt, message)

            sheet.update_cell(i, col_status, "ENVIADO")
            _log_csv(nome, telefone, tipo, "ENVIADO")
            logger.info("Linha %d (%s): ENVIADO com sucesso.", i, nome)

        except Exception as exc:
            erro_msg = str(exc)
            logger.error("Linha %d (%s): ERRO — %s", i, nome, erro_msg)
            sheet.update_cell(i, col_status, "ERRO")
            _log_csv(nome, telefone, tipo, "ERRO", erro_msg)

    logger.info("Processamento finalizado.")


if __name__ == "__main__":
    main()
