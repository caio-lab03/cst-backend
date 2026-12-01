"""Envio de e-mails transacionais (convites e redefinição de senha) via Resend.

Sem RESEND_API_KEY configurada (dev local), as funções simplesmente não enviam
nada e devolvem False — as rotas chamadoras tratam isso como fallback, sem
quebrar o fluxo (o convite/token já foi persistido antes de chegar aqui).
"""
import logging
from typing import Optional

import resend

from app.core.config import settings

logger = logging.getLogger(__name__)

resend.api_key = settings.RESEND_API_KEY


def _enviar(destinatario: str, assunto: str, html: str) -> bool:
    if not settings.RESEND_API_KEY:
        return False
    try:
        resend.Emails.send({
            "from": settings.EMAIL_FROM,
            "to": destinatario,
            "subject": assunto,
            "html": html,
        })
        return True
    except Exception:
        logger.exception("Falha ao enviar e-mail via Resend para %s", destinatario)
        return False


def enviar_convite(destinatario: str, nome: str, perfil: str, link: str) -> bool:
    html = f"""
    <p>Olá, {nome}!</p>
    <p>Você foi convidado(a) para a Plataforma CST com o perfil <strong>{perfil}</strong>.</p>
    <p><a href="{link}">Complete seu cadastro</a></p>
    <p>Este link expira em 7 dias.</p>
    """
    return _enviar(destinatario, "Convite — Plataforma CST", html)


def enviar_redefinicao_senha(destinatario: str, link: str) -> bool:
    html = f"""
    <p>Recebemos uma solicitação para redefinir sua senha na Plataforma CST.</p>
    <p><a href="{link}">Redefinir senha</a></p>
    <p>Este link expira em 2 horas. Se você não solicitou, ignore este e-mail.</p>
    """
    return _enviar(destinatario, "Redefinição de senha — Plataforma CST", html)
