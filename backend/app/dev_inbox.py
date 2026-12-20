"""Local-only verification and recovery inbox for Windows development."""
import asyncore
from collections import OrderedDict
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from html import escape
from threading import Lock, Thread
import re
import smtpd
from urllib.parse import urlsplit, parse_qs


inbox = OrderedDict()
mutex = Lock()
CAPACITY = 30
APP_ORIGIN = os.environ.get("ASPIRE_PUBLIC_ORIGIN", "http://127.0.0.1:3000")
CALLBACK = re.compile(
    re.escape(APP_ORIGIN) + r"/auth/callback\?token=[A-Za-z0-9_-]{43}&type=(?:email|recovery)(?=\s|$)"
)


class Inbox(smtpd.SMTPServer):
    def process_message(self, peer, mailfrom, rcpttos, data, **kwargs):
        message = BytesParser(policy=policy.default).parsebytes(data)
        content = message.get_body(preferencelist=("plain",)).get_content()
        match = CALLBACK.search(content)
        if not match:
            return "550 Invalid ASPIRE development callback."
        recipients = [recipient.strip().casefold() for recipient in rcpttos]
        if any(not recipient.endswith("@example.com") for recipient in recipients):
            return "550 Use a test @example.com address."
        with mutex:
            for recipient in recipients:
                inbox[recipient] = match[0]
                inbox.move_to_end(recipient)
            while len(inbox) > CAPACITY:
                inbox.popitem(last=False)


class Http(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        query = urlsplit(self.path)
        if self.headers.get("Host") != "127.0.0.1:55992":
            self.send_error(403)
            return
        if query.path == "/":
            self.page()
            return
        if query.path != "/latest":
            self.send_error(404)
            return
        key = parse_qs(query.query).get("email", [""])[0]
        with mutex:
            link = inbox.get(key) if key.endswith("@example.com") else None
        self.send_response(200 if link else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps({"link": link}).encode())

    def do_POST(self):
        origin = "http://127.0.0.1:55992"
        if (self.path != "/" or self.headers.get("Host") != "127.0.0.1:55992"
                or self.headers.get("Origin") != origin
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"):
            self.send_error(403)
            return
        length = self.headers.get("Content-Length", "")
        if not length.isascii() or not length.isdecimal() or len(length) > 4 or not 0 < int(length) <= 1024:
            self.send_error(400)
            return
        form = parse_qs(self.rfile.read(int(length)).decode("utf-8", errors="replace"))
        recipient = form.get("email", [""])[0].strip().lower()
        with mutex:
            link = inbox.get(recipient)
        message = '<p role="status">No local message found. Check the address or request a fresh link.</p>'
        if link:
            message = f'<p><a href="{escape(link, quote=True)}">Open latest ASPIRE email link</a></p>'
        self.page(message)

    def page(self, message=""):
        body = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>ASPIRE local inbox</title><main>
<h1>ASPIRE local inbox</h1>
<p>Enter the same test @example.com address you used to register. Messages stay on this computer.</p>
<form method="post" action="/">
<label for="email">Email address</label>
<input id="email" name="email" type="email" required maxlength="254">
<button type="submit">Find latest message</button>
</form>{message}</main></html>""".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        # Preserve the Origin on same-origin form submissions. The ASPIRE callback is cross-origin.
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    mail = Inbox(("127.0.0.1", 55991), None, data_size_limit=8192)
    http = ThreadingHTTPServer(("127.0.0.1", 55992), Http)
    Thread(target=http.serve_forever, daemon=True).start()
    print("Disposable SMTP and test inbox listening on loopback.", flush=True)
    asyncore.loop()
