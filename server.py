#!/usr/bin/env python3
import logging
import os
import socketserver

import dnslib
from dnslib import A, QTYPE, RR, DNSRecord

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger(__name__)

# Static DNS records — add entries as needed (trailing dot required)
RECORDS: dict[str, str] = {
    "example.com.": "1.2.3.4",
}

HOST = os.environ.get("FAKEDNS_HOST", "0.0.0.0")
PORT = int(os.environ.get("FAKEDNS_PORT", "8053"))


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


if __name__ == "__main__":
    log.info("FakeDNS listening on udp %s:%d", HOST, PORT)
    with socketserver.UDPServer((HOST, PORT), DNSHandler) as server:
        server.serve_forever()
