"""
Smoke-test for the Google Sheets integration layer.

Usage:
    python test_sheets.py
"""

import sys

import config
from services.sheets_service import SheetsService

logger = config.setup_logging("test_sheets")


def main() -> None:
    print("\n" + "=" * 50)
    print("  Google Sheets Integration Test")
    print("=" * 50 + "\n")

    try:
        service = SheetsService()
    except FileNotFoundError:
        logger.error(
            "Arquivo de credenciais não encontrado: %s\n"
            "Certifique-se de ter baixado o credentials.json da sua "
            "Service Account e apontado o caminho em .env.",
            config.GOOGLE_CREDENTIALS_FILE,
        )
        sys.exit(1)
    except ValueError as exc:
        logger.error("Erro de configuração: %s", exc)
        sys.exit(1)

    leads = service.get_pending_leads()

    if not leads:
        print("Nenhum lead pendente encontrado.\n")
        return

    print(f"Leads pendentes encontrados: {len(leads)}\n")
    print("-" * 50)

    for lead in leads:
        print(f"  Linha:         {lead['row_number']}")
        print(f"  Nome fantasia: {lead['nome_fantasia']}")
        print(f"  E-mail:        {lead['email']}")
        print(f"  Tipo:          {lead['tipo']}")
        print("-" * 50)


if __name__ == "__main__":
    main()
