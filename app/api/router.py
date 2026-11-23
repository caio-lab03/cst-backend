"""Roteador principal agregando todas as rotas da versão 1 da API."""
from fastapi import APIRouter

from app.api.routes import (
    agenda,
    auth,
    avaliacoes,
    convites,
    dashboard,
    materiais,
    perfil,
    usuarios,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Autenticação"])
api_router.include_router(usuarios.router, prefix="/usuarios", tags=["Gestão de Usuários & Convites"])
api_router.include_router(convites.router, prefix="/convite", tags=["Convites (Pública)"])
api_router.include_router(perfil.router, prefix="/perfil", tags=["Perfil do Usuário"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(agenda.router, prefix="/agenda", tags=["Agenda"])
api_router.include_router(materiais.router, prefix="/materiais", tags=["Materiais"])
api_router.include_router(avaliacoes.router, prefix="/avaliacoes", tags=["Avaliações & Certificados"])
