"""Email in uscita (per ora solo le segnalazioni degli utenti). Senza account configurato in .env non parte niente."""
import smtplib
from email.message import EmailMessage

from flask import current_app


LOGO_PATH = "/brand/logo-tondo.png"  # nella cartella pubblica del sito: il logo nell'intestazione delle email


def enabled():
    c = current_app.config
    return bool(c["REPORT_EMAIL"] and c["MAIL_SERVER"] and c["MAIL_USERNAME"] and c["MAIL_PASSWORD"])


def enabled_for_users():
    """Posta pronta per scrivere agli utenti (non serve REPORT_EMAIL, che è solo per le segnalazioni)."""
    c = current_app.config
    return bool(c["MAIL_SERVER"] and c["MAIL_USERNAME"] and c["MAIL_PASSWORD"])


def send(to, subject, body, reply_to=None, html=None):
    """Manda una mail (testo semplice, con una versione grafica se c'è `html`). Restituisce True se è partita."""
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
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(c["MAIL_SERVER"], c["MAIL_PORT"], timeout=15) as smtp:
            smtp.starttls()
            smtp.login(c["MAIL_USERNAME"], c["MAIL_PASSWORD"])
            smtp.send_message(msg)
        return True
    except Exception:  # server di posta giù o password sbagliata: la segnalazione resta salvata
        current_app.logger.exception("Email non inviata")
        return False


def brand():
    """Nome e logo per le email: in FantaGazze la squadra, nell'app generale il nome dell'app."""
    c = current_app.config
    base = c.get("PUBLIC_URL", "")
    return {"name": c.get("TEAM_NAME") or "FantaSquadre", "logo": f"{base}{LOGO_PATH}" if base else "",
            "color": c.get("MAIL_COLOR") or "#7a1f2b"}


def render(title, paragraphs, button=None, note=""):
    """Email con grafica semplice: fascia con logo e nome, testo, pulsante grande, nota in fondo. Restituisce
    (testo semplice, html): chi non vede l'html legge il testo, con il link scritto per esteso."""
    from html import escape

    b = brand()
    plain = [title, ""] + list(paragraphs)
    if button:
        plain += ["", f"{button[0]}: {button[1]}"]
    if note:
        plain += ["", note]
    paras = "".join(f'<p style="margin:0 0 14px;line-height:1.5">{escape(p)}</p>' for p in paragraphs)
    logo = (f'<img src="{escape(b["logo"])}" width="40" height="40" alt="" style="border-radius:50%;vertical-align:middle;'
            f'margin-right:10px">' if b["logo"] else "")
    btn = (f'<p style="margin:22px 0"><a href="{escape(button[1])}" style="background:{b["color"]};color:#ffffff;'
           f'padding:13px 24px;border-radius:10px;text-decoration:none;font-weight:bold;display:inline-block">'
           f'{escape(button[0])}</a></p>') if button else ""
    foot = f'<p style="margin:18px 0 0;font-size:13px;color:#7a6569">{escape(note)}</p>' if note else ""
    html = (f'<div style="background:#f6f2f0;padding:24px 12px;font-family:-apple-system,Segoe UI,Arial,sans-serif;color:#24161a">'
            f'<div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:16px;overflow:hidden">'
            f'<div style="background:{b["color"]};color:#ffffff;padding:16px 20px;font-size:18px;font-weight:bold">{logo}{escape(b["name"])}</div>'
            f'<div style="padding:22px 20px"><h1 style="font-size:20px;margin:0 0 14px">{escape(title)}</h1>{paras}{btn}{foot}</div>'
            f'</div></div>')
    return "\n".join(plain), html
