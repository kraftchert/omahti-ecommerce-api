"""
email.py — Email sending via Resend HTTP API.

Behaviour matrix:
┌─────────────────────┬──────────┬────────────────────────────────────────────────┐
│ RESEND_API_KEY set? │  DEBUG   │ What happens                                   │
├─────────────────────┼──────────┼────────────────────────────────────────────────┤
│ Yes                 │ any      │ Real email sent via Resend API                 │
│ No / empty          │ True     │ Token printed to console + returned in response │
│ No / empty          │ False    │ Token printed to console (silent in response)  │
└─────────────────────┴──────────┴────────────────────────────────────────────────┘
"""

import logging
from typing import Optional
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


# ── Internal helpers ──────────────────────────────────────────────────────────

async def _send_via_resend(to: str, subject: str, html: str) -> None:
    """POST to Resend API. Logs a warning on failure (non-fatal)."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.RESEND_FROM_EMAIL,
                "to": [to],
                "subject": subject,
                "html": html,
            },
        )
        if response.status_code not in (200, 201):
            logger.warning(
                "Resend API error [%s]: %s", response.status_code, response.text
            )


def _console_fallback(email_type: str, to: str, token: str) -> None:
    """Print token to console when Resend is not configured."""
    separator = "=" * 60
    logger.warning(separator)
    logger.warning("📧  [DEV MODE] Email not sent — Resend API key not configured")
    logger.warning("    Type    : %s", email_type)
    logger.warning("    To      : %s", to)
    logger.warning("    Token   : %s", token)
    logger.warning(separator)


def _use_resend() -> bool:
    return bool(settings.RESEND_API_KEY and settings.RESEND_API_KEY.strip())


# ── Public API ────────────────────────────────────────────────────────────────

class EmailResult:
    """
    Returned by every send_* function.
    In production: sent=True, debug_token=None.
    In dev/no-key: sent=False, debug_token=<token string>.
    """

    def __init__(self, sent: bool, debug_token: Optional[str] = None):
        self.sent = sent
        self.debug_token = debug_token


async def send_verification_email(
    email: str, full_name: str, token: str
) -> EmailResult:
    """Send account verification email. Returns EmailResult with optional debug token."""
    if _use_resend():
        verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
        html = f"""
        <div style="font-family:sans-serif;max-width:600px;margin:auto">
          <h2>Hi {full_name}, welcome to {settings.APP_NAME}!</h2>
          <p>Please verify your email address by clicking the button below:</p>
          <a href="{verify_url}"
             style="background:#4F46E5;color:white;padding:12px 24px;
                    border-radius:6px;text-decoration:none;display:inline-block;margin:16px 0">
            Verify Email
          </a>
          <p style="color:#6B7280;font-size:14px">
            This link expires in 24 hours.<br>
            If you did not create an account, you can safely ignore this email.
          </p>
        </div>
        """
        try:
            await _send_via_resend(email, f"Verify your {settings.APP_NAME} account", html)
        except Exception as exc:
            logger.warning("Failed to send verification email: %s", exc)
        return EmailResult(sent=True)
    else:
        _console_fallback("VERIFY EMAIL", email, token)
        return EmailResult(sent=False, debug_token=token)


async def send_password_reset_email(
    email: str, full_name: str, token: str
) -> EmailResult:
    """Send password reset email. Returns EmailResult with optional debug token."""
    if _use_resend():
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        html = f"""
        <div style="font-family:sans-serif;max-width:600px;margin:auto">
          <h2>Hi {full_name},</h2>
          <p>We received a request to reset your {settings.APP_NAME} password.</p>
          <a href="{reset_url}"
             style="background:#DC2626;color:white;padding:12px 24px;
                    border-radius:6px;text-decoration:none;display:inline-block;margin:16px 0">
            Reset Password
          </a>
          <p style="color:#6B7280;font-size:14px">
            This link expires in 1 hour.<br>
            If you did not request this, you can safely ignore this email.
          </p>
        </div>
        """
        try:
            await _send_via_resend(email, f"Reset your {settings.APP_NAME} password", html)
        except Exception as exc:
            logger.warning("Failed to send password reset email: %s", exc)
        return EmailResult(sent=True)
    else:
        _console_fallback("PASSWORD RESET", email, token)
        return EmailResult(sent=False, debug_token=token)
