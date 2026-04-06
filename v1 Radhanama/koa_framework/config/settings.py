"""Configurações centralizadas do framework KOA.

Este módulo centraliza todas as configurações utilizadas pelo framework,
incluindo modelos LLM, chaves de API e caminhos padrão.
"""

import os
from typing import Optional


class Settings:
    """Classe de configuração central do framework KOA."""

    # Modelos LLM padrão
    DEFAULT_MODEL = "gemini-2.0-flash-lite"
    FLASH_MODEL = "gemini-2.0-flash"
    LITE_MODEL = "gemini-2.0-flash-lite"

    # Variáveis de ambiente
    API_KEY_ENV_VAR = "GOOGLE_API_KEY"

    # Configurações de encoding
    DEFAULT_ENCODING = "utf-8"

    # Configurações de Prolog
    PROLOG_FILE_EXTENSION = ".pl"
    TEXT_FILE_EXTENSION = ".txt"

    @staticmethod
    def get_api_key(env_var: str = None) -> Optional[str]:
        """Recupera a chave de API do ambiente.

        Args:
            env_var: Nome da variável de ambiente. Se None, usa API_KEY_ENV_VAR.

        Returns:
            A chave de API ou None se não encontrada.
        """
        var_name = env_var or Settings.API_KEY_ENV_VAR
        return os.environ.get(var_name)

    @staticmethod
    def validate_api_key(env_var: str = None) -> str:
        """Valida e retorna a chave de API.

        Args:
            env_var: Nome da variável de ambiente.

        Returns:
            A chave de API.

        Raises:
            ValueError: Se a chave não estiver configurada.
        """
        var_name = env_var or Settings.API_KEY_ENV_VAR
        api_key = Settings.get_api_key(var_name)
        if not api_key:
            raise ValueError(
                f"Environment variable '{var_name}' must be set with the API key. "
                f"Please set it with: export {var_name}='your-api-key'"
            )
        return api_key


# Instância global de configurações
settings = Settings()
