"""Sends one test email with settings given as JSON on standard input. deploy/mail.ps1 runs this before saving them."""

import json
import smtplib
import ssl
import sys
from email.message import EmailMessage


def main():
    given = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    message = EmailMessage()
    message["Subject"] = "SaralPay can send email"
    message["From"] = f"SaralPay <{given['sender']}>"
    message["To"] = given["to"]
    message.set_content(
        "This is a test. Invitations, password links and sign-in codes will come from this address."
    )
    secure, port = ssl.create_default_context(), int(given["port"])
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(given["server"], port, timeout=20, context=secure)
        else:
            server = smtplib.SMTP(given["server"], port, timeout=20)
        with server:
            if port != 465:
                server.starttls(context=secure)
            server.login(given["login"], given["password"])
            server.send_message(message)
    except smtplib.SMTPAuthenticationError:
        sys.exit("The mail provider refused the login or password.")
    except (OSError, smtplib.SMTPException) as problem:
        sys.exit(f"The email was not sent: {problem}")
    print("Sent")


if __name__ == "__main__":
    main()
