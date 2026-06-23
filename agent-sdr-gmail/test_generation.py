"""
Smoke-test for the email generation layer.

Usage:
    python test_generation.py
"""

import sys

import config
from services.llm_service import LLMService

logger = config.setup_logging("test_generation")

TEST_CASES = [
    {"nome": "Lavanderia São Lucas", "tipo": "Hospitalar"},
    {"nome": "Lavanderia Industrial Paulista", "tipo": "Industrial"},
]


def main() -> None:
    print("\n" + "=" * 56)
    print("  Email Generation Test")
    print("=" * 56)

    try:
        service = LLMService()
    except ValueError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    for case in TEST_CASES:
        nome = case["nome"]
        tipo = case["tipo"]

        print(f"\n>>> {nome}  [{tipo}]")
        print("-" * 56)

        try:
            result = service.generate_email(nome=nome, tipo=tipo)
            print(f"ASSUNTO:\n{result['subject']}\n")
            print(f"CORPO:\n{result['body']}")
        except Exception as exc:
            logger.error("Erro ao gerar email para '%s': %s", nome, exc)

        print("-" * 56)


if __name__ == "__main__":
    main()
