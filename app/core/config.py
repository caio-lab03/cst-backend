import json
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação carregadas de variáveis de ambiente ou .env."""

    PROJECT_NAME: str = "Plataforma Educacional de Saúde"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "sua_chave_secreta_super_segura_aqui_para_desenvolvimento"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 horas
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/cst_health_db"
    # true = usa o InMemoryMockRepository em vez do Postgres (dev local sem acesso de rede ao Supabase).
    USE_MOCK_REPOSITORY: bool = False

    # E-mail transacional (Resend) — convites e redefinição de senha.
    # Vazio = não envia e-mail de verdade (o token de redefinição só aparece na resposta da API com USE_MOCK_REPOSITORY=true).
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "Plataforma CST <onboarding@resend.dev>"
    FRONTEND_URL: str = "http://localhost:3000"

    FRONTEND_CORS_ORIGINS: Union[List[str], str] = [
        "*",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8000",
    ]


    @field_validator("FRONTEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Converte origens CORS de string (separada por vírgula ou JSON) em lista de strings."""
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("[") and v_stripped.endswith("]"):
                try:
                    parsed = json.loads(v_stripped)
                    if isinstance(parsed, list):
                        return [str(item).strip() for item in parsed if str(item).strip()]
                except Exception:
                    pass
            return [origin.strip() for origin in v_stripped.split(",") if origin.strip()]
        elif isinstance(v, list):
            return [str(item).strip() for item in v if str(item).strip()]
        return []

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
