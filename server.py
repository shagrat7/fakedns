#!/usr/bin/env python3
import json
import logging
import os
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import dnslib
from dnslib import A, QTYPE, RR, DNSRecord

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger(__name__)

RECORDS: dict[str, str] = {
    "example.com.": "1.2.3.4",
}

HOST = os.environ.get("FAKEDNS_HOST", "0.0.0.0")
PORT = int(os.environ.get("FAKEDNS_PORT", "8053"))
HTTP_PORT = int(os.environ.get("FAKEDNS_HTTP_PORT", "8080"))


class DNSHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        data, sock = self.request
        try:
            request = DNSRecord.parse(data)
        except Exception as exc:
            log.warning("Unparseable request from %s: %s", self.client_address[0], exc)
            return

        qname = str(request.q.qname)
        qtype_name = QTYPE.get(request.q.qtype, str(request.q.qtype))
        log.info("query from=%s type=%s name=%s", self.client_address[0], qtype_name, qname)

        reply = request.reply()

        if request.q.qtype == QTYPE.A and qname in RECORDS:
            reply.add_answer(RR(qname, QTYPE.A, rdata=A(RECORDS[qname]), ttl=60))
        else:
            reply.header.rcode = dnslib.RCODE.NXDOMAIN

        sock.sendto(reply.pack(), self.client_address)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/healthz":
            self._respond(200, {"status": "ok"})
        elif parsed.path == "/resolve":
            params = parse_qs(parsed.query)
            name = params.get("name", [None])[0]
            if not name:
                self._respond(400, {"error": "missing ?name= parameter"})
                return
            fqdn = name if name.endswith(".") else name + "."
            if fqdn in RECORDS:
                self._respond(200, {"name": name, "address": RECORDS[fqdn]})
            else:
                self._respond(404, {"name": name, "error": "NXDOMAIN"})
        else:
            self._respond(404, {"error": "not found"})

    def _respond(self, code: int, body: dict) -> None:
        payload = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args) -> None:
        log.info("http from=%s %s", self.address_string(), fmt % args)


if __name__ == "__main__":
    udp_server = socketserver.UDPServer((HOST, PORT), DNSHandler)
    threading.Thread(target=udp_server.serve_forever, daemon=True).start()
    log.info("FakeDNS listening on udp %s:%d", HOST, PORT)

    log.info("HTTP listening on tcp %s:%d", HOST, HTTP_PORT)
    HTTPServer((HOST, HTTP_PORT), HealthHandler).serve_forever()
