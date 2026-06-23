"""
Teste manual de envio via WhatsApp Business Cloud API.

Uso:
    1. Copie .env.example para .env e preencha as variáveis.
    2. Defina TEST_PHONE_NUMBER abaixo com o número de destino.
    3. Execute: python test_whatsapp.py
"""

import json
import os

from dotenv import load_dotenv

load_dotenv()

from services.whatsapp_service import send_whatsapp_message

# -----------------------------------------------------------------------
# Número de destino para teste (formato E.164 sem '+', ex: 5511999999999)
# -----------------------------------------------------------------------
TEST_PHONE_NUMBER = "5511999999999"  # <- altere para o número desejado

TEST_MESSAGE = (
    "Olá! Esta é uma mensagem de teste enviada via WhatsApp Business Cloud API. "
    "Se você recebeu isto, a integração está funcionando corretamente."
)


def main() -> None:
    print("=" * 60)
    print("TESTE — WhatsApp Business Cloud API")
    print("=" * 60)
    print(f"WHATSAPP_PHONE_NUMBER_ID : {os.getenv('WHATSAPP_PHONE_NUMBER_ID')}")
    print(f"Destinatário             : {TEST_PHONE_NUMBER}")
    print(f"Mensagem                 : {TEST_MESSAGE}")
    print("-" * 60)

    try:
        response = send_whatsapp_message(TEST_PHONE_NUMBER, TEST_MESSAGE)
        print("✓ Mensagem enviada com sucesso!")
        print("Resposta da API:")
        print(json.dumps(response, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(f"✗ Erro ao enviar mensagem: {exc}")
        raise


if __name__ == "__main__":
    main()
