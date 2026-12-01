import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api_router
from app.core.config import settings

logger = logging.getLogger("uvicorn.error")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend da Plataforma Educacional de Saúde com arquitetura limpa e desenvolvimento orientado a contratos.",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.exception_handler(Exception)
async def tratador_excecao_nao_tratada(request: Request, exc: Exception) -> JSONResponse:
    """Garante que toda resposta é JSON — sem isso, um erro não tratado (ex: falha de
    conexão com o banco) volta como texto puro e quebra qualquer cliente que espera JSON.
    """
    logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Erro interno do servidor. Tente novamente em instantes."})

# Configuração flexível de CORS para testes locais e deploy no Render
cors_origins = [str(origin).rstrip("/") for origin in settings.FRONTEND_CORS_ORIGINS] if settings.FRONTEND_CORS_ORIGINS else ["*"]
if "*" in cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# Inclusão de todas as rotas da API v1
app.include_router(api_router, prefix=settings.API_V1_STR)



@app.get("/health", tags=["Health"])
def health_check():
    """Endpoint de verificação de saúde da aplicação."""
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "api_v1_path": settings.API_V1_STR,
    }


@app.get("/", tags=["Root"])
def root():
    """Endpoint raiz com informações e links úteis."""
    return {
        "message": f"Bem-vindo à API da {settings.PROJECT_NAME}",
        "documentation": "/docs",
        "redoc": "/redoc",
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import os
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)

