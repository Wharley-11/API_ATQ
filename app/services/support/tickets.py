"""
app/services/support/tickets.py -- Envio de e-mail para pedidos de
troca/devolucao, tratados como "abertura de ticket" por e-mail.

Duas formas de envio, nessa ordem de preferencia:
    1. Resend (https://resend.com) via API REST simples (httpx) -- se
       `settings.resend_api_key` estiver configurada. E a opcao moderna
       recomendada: API HTTP simples, boa entregabilidade, sem gerenciar
       conexao SMTP.
    2. SMTP puro (biblioteca padrao `smtplib`) como fallback -- funciona
       com qualquer provedor (incluindo Outlook/Office365), sem depender de
       um servico terceiro, mas com entregabilidade e configuracao mais
       manuais.

Se nenhuma das duas estiver configurada, a funcao lanca uma excecao clara
em vez de falhar silenciosamente -- perder um pedido de troca/devolucao
sem avisar ninguem seria pior do que travar a requisicao com um erro 503
explicito.
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

import httpx
from fastapi import HTTPException, status

from app.config import settings

RESEND_API_URL = "https://api.resend.com/emails"


async def send_return_ticket_email(
    *,
    ticket_id: str,
    order_id: str,
    customer_email: str,
    customer_name: str,
    kind: str,
    reason: str,
) -> None:
    subject = f"[Ticket {kind.upper()}] Pedido {order_id}"
    body_html = f"""
    <h3>Solicitacao de {kind}</h3>
    <p><b>Ticket:</b> {ticket_id}</p>
    <p><b>Pedido:</b> {order_id}</p>
    <p><b>Cliente:</b> {customer_name} ({customer_email})</p>
    <p><b>Motivo informado:</b></p>
    <p>{reason}</p>
    """

    if settings.resend_api_key:
        await _send_via_resend(subject=subject, html=body_html)
        return

    if settings.smtp_host:
        _send_via_smtp(subject=subject, html=body_html)
        return

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Envio de e-mail de suporte nao configurado.",
    )


async def _send_via_resend(*, subject: str, html: str) -> None:
    headers = {"Authorization": f"Bearer {settings.resend_api_key}", "Content-Type": "application/json"}
    payload = {
        "from": f"Suporte Alcateia <onboardin@{_resend_sender_domain()}>",
        "to": [settings.support_email],
        "subject": subject,
        "html": html,
    }
    async with httpx.AsyncClient(timeout=10.0) as http:
        response = await http.post(RESEND_API_URL, headers=headers, json=payload)
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel enviar o e-mail de suporte.",
        )


def _resend_sender_domain() -> str:
    # Ajuste para um dominio verificado na sua conta Resend.
    return "resend.dev"


def _send_via_smtp(*, subject: str, html: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_user
    message["To"] = settings.support_email
    message.set_content("Este e-mail requer um cliente compativel com HTML.")
    message.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except smtplib.SMTPException as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel enviar o e-mail de suporte.",
        ) from exc
