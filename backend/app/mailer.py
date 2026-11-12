"""Email in uscita (per ora solo le segnalazioni degli utenti). Senza account configurato in .env non parte niente."""
import smtplib
from email.message import EmailMessage

from flask import current_app


def enabled():
    c = current_app.config
    return bool(c["REPORT_EMAIL"] and c["MAIL_SERVER"] and c["MAIL_USERNAME"] and c["MAIL_PASSWORD"])


def enabled_for_users():
    """Posta pronta per scrivere agli utenti (non serve REPORT_EMAIL, che è solo per le segnalazioni)."""
    c = current_app.config
    return bool(c["MAIL_SERVER"] and c["MAIL_USERNAME"] and c["MAIL_PASSWORD"])


def send(to, subject, body, reply_to=None):
    """Manda una mail di solo testo. Restituisce True se è partita."""
    if not enabled_for_users():
        return False
    c = current_app.config
    msg = EmailMessage()
    msg["From"] = c["MAIL_USERNAME"]
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to  # rispondendo alla mail si scrive direttamente a chi ha segnalato
    msg.set_content(body)
    try:
        with smtplib.SMTP(c["MAIL_SERVER"], c["MAIL_PORT"], timeout=15) as smtp:
            smtp.starttls()
            smtp.login(c["MAIL_USERNAME"], c["MAIL_PASSWORD"])
            smtp.send_message(msg)
        return True
    except Exception:  # server di posta giù o password sbagliata: la segnalazione resta salvata
        current_app.logger.exception("Email non inviata")
        return False
