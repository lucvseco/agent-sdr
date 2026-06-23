import os

import requests
from dotenv import load_dotenv

load_dotenv()

_API_BASE = "https://graph.facebook.com/v19.0"


def send_whatsapp_message(phone_number: str, message: str) -> dict:
    """
    Envia mensagem de texto via WhatsApp Business Cloud API.

    Args:
        phone_number: Número no formato E.164 sem o '+' (ex: 5511999999999).
        message: Texto da mensagem.

    Returns:
        JSON de resposta da API.

    Raises:
        requests.HTTPError: Se a API retornar status de erro.
        ValueError: Se variáveis de ambiente obrigatórias não estiverem definidas.
    """
    access_token = os.getenv("WHATSAPP_ACCESS_TOKEN")
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")

    if not access_token:
        raise ValueError("WHATSAPP_ACCESS_TOKEN não definido no .env")
    if not phone_number_id:
        raise ValueError("WHATSAPP_PHONE_NUMBER_ID não definido no .env")

    url = f"{_API_BASE}/{phone_number_id}/messages"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message,
        },
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()
