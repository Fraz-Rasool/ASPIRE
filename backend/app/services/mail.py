from contextlib import contextmanager
from email.message import EmailMessage
from smtplib import SMTP, SMTPAuthenticationError, SMTPException, SMTP_SSL
from ssl import create_default_context
from urllib.parse import urlencode

from starlette.concurrency import run_in_threadpool

from app.config import Settings


class MailUnavailable(Exception):
    pass


class SmtpMailer:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def send(self, recipient: str, purpose: str, proof: str):
        try:
            await run_in_threadpool(self._send, recipient, purpose, proof)
        except (SMTPException, OSError, ValueError):
            raise MailUnavailable from None

    def _send(self, recipient: str, purpose: str, proof: str):
        settings = self.settings
        query = urlencode({"token": proof, "type": purpose})
        action = "Verify your ASPIRE email" if purpose == "email" else "Reset your ASPIRE password"
        message = EmailMessage()
        message["From"] = settings.smtp_sender
        message["To"] = recipient
        message["Subject"] = action
        message.set_content(
            f"{action}\n\n{settings.aspire_public_origin}/auth/callback?{query}\n\n"
            "Only continue if you requested this message."
        )
        with self.connect() as client:
            client.send_message(message)

    @contextmanager
    def connect(self):
        settings = self.settings
        if not settings.smtp_host:
            raise MailUnavailable
        if settings.smtp_security == "tls":
            client = SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=8, context=create_default_context())
        else:
            client = SMTP(settings.smtp_host, settings.smtp_port, timeout=8)
        with client:
            if settings.smtp_security == "starttls":
                client.starttls(context=create_default_context())
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            yield client


if __name__ == "__main__":
    try:
        settings = Settings()
    except ValueError:
        raise SystemExit("SMTP configuration is invalid. Check backend/.env.") from None
    if not settings.gmail_delivery:
        raise SystemExit("Set up an authenticated SMTP relay before checking Gmail delivery.")
    try:
        with SmtpMailer(settings).connect() as client:
            client.noop()
    except SMTPAuthenticationError:
        raise SystemExit("The SMTP relay rejected the sender credentials.") from None
    except (SMTPException, OSError):
        raise SystemExit("Could not establish a secure SMTP connection to the relay.") from None
    print("Authenticated SMTP connection verified. No email was sent.")
