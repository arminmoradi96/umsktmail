#!/usr/bin/env python3
"""UMSKT-Mail: answer installation IDs from POP3 subject lines via SMTP."""
import configparser
import email
import email.policy
import email.utils
import logging
import poplib
import re
import smtplib
import ssl
import subprocess
import sys
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

VERSION = "1.0.6"
CONFIG = "/etc/umsktmail/config.ini"
ALLOWED_SENDERS = "/etc/umsktmail/allowed_senders.txt"
MAX_MESSAGES_PER_RUN = 20
# Plausible installation ID length (digits only). UMSKT does the exact check;
# this only filters out subjects that cannot be an installation ID at all.
MIN_ID_DIGITS = 40
MAX_ID_DIGITS = 70

SYSTEM_LOCAL_PARTS = {
    "mailer-daemon", "postmaster", "noreply", "no-reply", "donotreply",
    "do-not-reply", "bounce", "bounces",
}

log = logging.getLogger("umsktmail")


def load_allowed_senders():
    """Return a set of allowed addresses/@domains, or None if everyone is allowed."""
    path = Path(ALLOWED_SENDERS)
    if not path.exists():
        return None
    entries = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip().lower()
        if line and not line.startswith("#"):
            entries.add(line)
    return entries or None


def sender_allowed(address, allowed):
    if allowed is None:
        return True
    address = address.lower()
    return address in allowed or "@" + address.rsplit("@", 1)[-1] in allowed


def automatic_reason(msg, sender, own_address):
    """Return why a message must not be answered (loop protection), else None."""
    auto = str(msg.get("Auto-Submitted", "")).strip().lower()
    if auto and auto != "no":
        return "Auto-Submitted: " + auto
    if str(msg.get("Precedence", "")).strip().lower() in ("bulk", "junk", "list", "auto_reply"):
        return "Precedence header"
    for header in ("X-Autoreply", "X-Autorespond", "List-Id", "List-Unsubscribe"):
        if msg.get(header):
            return header + " header"
    if str(msg.get("Return-Path", "")).strip() == "<>":
        return "empty Return-Path (bounce)"
    if sender.split("@", 1)[0].lower() in SYSTEM_LOCAL_PARTS:
        return "system sender address"
    if own_address and sender.lower() == own_address.lower():
        return "own address"
    return None


def one_line(value):
    return " ".join(str(value).split())


def extract_installation_id(subject):
    """Return the digits of the installation ID, or None if the format is invalid."""
    text = re.sub(r"^\s*((re|aw|fwd?|wg)\s*:\s*)+", "", subject, flags=re.I)
    if re.search(r"[^0-9\s-]", text):
        return None
    digits = re.sub(r"[^0-9]", "", text)
    return digits if MIN_ID_DIGITS <= len(digits) <= MAX_ID_DIGITS else None


def build_reply(cfg, msg, recipient, subject, body):
    reply = EmailMessage()
    reply["Subject"] = "Re: " + subject
    reply["From"] = email.utils.formataddr(
        (cfg.get("general", "sender_name"), cfg.get("smtp", "username")))
    reply["To"] = recipient
    reply["Date"] = email.utils.format_datetime(datetime.now().astimezone())
    reply["Message-ID"] = email.utils.make_msgid()
    original_id = one_line(msg.get("Message-ID", ""))
    if original_id:
        reply["In-Reply-To"] = original_id
        references = one_line(msg.get("References", ""))
        reply["References"] = (references + " " + original_id).strip()
    # RFC 3834: mark this as an automatic reply so that other systems do not answer it.
    reply["Auto-Submitted"] = "auto-replied"
    reply["X-Auto-Response-Suppress"] = "All"
    reply["X-Mailer"] = "UMSKT-Mail/" + VERSION
    reply.set_content(body + "\n")
    return reply


def access_hint(path):
    """Explain a permission error: the service user cannot run UMSKT."""
    hint = "Permission denied: cannot run {} as service user umsktmail.".format(path)
    if path.startswith("/home/") or path.startswith("/root/"):
        hint += " Home directories are not accessible to the service;"
    return hint + " copy UMSKT to /usr/local/bin/umskt and update the path (sudo umsktmail-reconfigure)."


def handle_message(cfg, msg, allowed, say):
    """Return a reply message, or None if the message is to be deleted unanswered."""
    recipient = email.utils.parseaddr(str(msg.get("From", "")))[1]
    if not recipient or "@" not in recipient:
        log.warning("Ignoring message without valid sender address")
        return None
    reason = automatic_reason(msg, recipient, cfg.get("smtp", "username"))
    if reason:
        log.info("Ignoring automatic message from %s (%s)", recipient, reason)
        return None
    if not sender_allowed(recipient, allowed):
        log.info("Ignoring message from %s (not in allowed_senders.txt)", recipient)
        return None
    subject = one_line(msg.get("Subject", "")) or say("(kein Betreff)", "(no subject)")
    installation_id = extract_installation_id(subject)
    if installation_id is None:
        log.info("Invalid installation ID format from %s; sending help text", recipient)
        body = say(
            "Die Betreffzeile enthält keine gültige Installations-ID.\n"
            "Bitte nur die Installations-ID als Betreff senden: Ziffern, "
            "wahlweise mit Bindestrichen oder Leerzeichen.",
            "The subject line does not contain a valid installation ID.\n"
            "Please send only the installation ID as the subject: digits, "
            "optionally with hyphens or spaces.")
        return build_reply(cfg, msg, recipient, subject, body)
    umskt = cfg.get("umskt", "path")
    try:
        result = subprocess.run(
            [umskt, "-i", installation_id],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", timeout=120, check=False)
    except FileNotFoundError:
        raise RuntimeError("UMSKT not found: {} (check [umskt] path in {})".format(umskt, CONFIG)) from None
    except PermissionError:
        raise RuntimeError(access_hint(umskt)) from None
    # An invalid installation ID is a handled user error, not a service failure.
    if result.returncode != 0:
        log.info("UMSKT returned exit code %d for %s; sending its message",
                 result.returncode, recipient)
    output = result.stdout.strip() or say(
        "UMSKT hat keine Ausgabe geliefert (Exit-Code: {}).".format(result.returncode),
        "UMSKT produced no output (exit code: {}).".format(result.returncode))
    log.info("Replying to %s", recipient)
    return build_reply(cfg, msg, recipient, subject, output)


def connect_smtp(cfg, context):
    smtp = smtplib.SMTP(cfg.get("smtp", "server"), cfg.getint("smtp", "port"), timeout=30)
    try:
        if cfg.getboolean("smtp", "starttls", fallback=True):
            smtp.starttls(context=context)
        smtp.login(cfg.get("smtp", "username"), cfg.get("smtp", "password"))
    except Exception:
        smtp.close()
        raise
    return smtp


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(CONFIG, encoding="utf-8"):
        raise RuntimeError("Configuration missing / Konfiguration fehlt")
    de = cfg.get("general", "language", fallback="de") == "de"

    def say(german, english):
        return german if de else english

    allowed = load_allowed_senders()
    # Verify server certificates; Python's poplib/smtplib defaults do not.
    context = ssl.create_default_context()
    pop = poplib.POP3_SSL(cfg.get("pop3", "server"), cfg.getint("pop3", "port"),
                          timeout=30, context=context)
    smtp = None
    failed = False
    try:
        pop.user(cfg.get("pop3", "username"))
        pop.pass_(cfg.get("pop3", "password"))
        count = len(pop.list()[1])
        if count > MAX_MESSAGES_PER_RUN:
            log.info("%d messages waiting; processing %d in this run", count, MAX_MESSAGES_PER_RUN)
        # Oldest message first.
        for number in range(1, min(count, MAX_MESSAGES_PER_RUN) + 1):
            _, lines, _ = pop.retr(number)
            msg = email.message_from_bytes(b"\r\n".join(lines), policy=email.policy.default)
            try:
                reply = handle_message(cfg, msg, allowed, say)
            except Exception as exc:  # keep the message, continue with the next one
                log.error("Message %d kept for a later run: %s", number, exc)
                failed = True
                continue
            if reply is not None:
                try:
                    if smtp is None:
                        smtp = connect_smtp(cfg, context)
                    smtp.send_message(reply)
                except smtplib.SMTPRecipientsRefused:
                    log.warning("Recipient refused by SMTP server; message %d deleted", number)
                except (smtplib.SMTPException, OSError) as exc:
                    log.error("SMTP delivery failed, stopping this run: %s", exc)
                    failed = True
                    break
            # Delete only after successful delivery (or deliberate ignore).
            pop.dele(number)
    finally:
        if smtp is not None:
            try:
                smtp.quit()
            except (smtplib.SMTPException, OSError):
                smtp.close()
        # QUIT commits the deletions of all messages handled so far.
        try:
            pop.quit()
        except (OSError, poplib.error_proto):
            pop.close()
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log.exception("UMSKT-Mail failed")
        sys.exit(1)
