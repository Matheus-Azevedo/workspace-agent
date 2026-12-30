"""O certificado da escuta da casa e a prova de que quem o apresenta conhece o segredo do celular.

O certificado é autoassinado: nenhuma autoridade responde por um endereço de rede local. O app pede
a prova antes de mandar o segredo. Ela amarra o segredo à impressão do certificado, então um
computador no meio do caminho, com outro certificado, não consegue fazê-la (ADR-009).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import ssl
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

CERT_FILE = "casa-tls.pem"
PROOF_LABEL = "workspace-agent/identidade/v1"
NONCE = re.compile(r"[A-Za-z0-9_-]{22,64}")
YEARS = 20


@dataclass(frozen=True)
class HouseTls:
    context: ssl.SSLContext
    fingerprint: str


def proof(secret: str, nonce: str, fingerprint: str) -> str:
    message = f"{PROOF_LABEL}\n{nonce}\n{fingerprint}".encode("ascii")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def load_house_tls(root: Path) -> HouseTls:
    """Lê o certificado de `root` ou cria um. O app não o guarda: trocar o arquivo não pede novo pareamento."""
    path = root / CERT_FILE
    try:
        found = _read(path)
        os.chmod(path, 0o600)
        return found
    except (OSError, ValueError):
        _write(path)
    return _read(path)


def _read(path: Path) -> HouseTls:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(path)
    text = path.read_text(encoding="ascii")
    begin, end = text.index("-----BEGIN CERTIFICATE-----"), text.index("-----END CERTIFICATE-----")
    der = ssl.PEM_cert_to_DER_cert(text[begin:end] + "-----END CERTIFICATE-----\n")
    return HouseTls(context, hashlib.sha256(der).hexdigest())


def _write(path: Path) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "workspace-agent")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        # Um celular com o relógio atrasado ainda aceita.
        .not_valid_before(now - timedelta(days=2))
        .not_valid_after(now + timedelta(days=365 * YEARS))
        .sign(key, hashes.SHA256())
    )
    raw = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ) + certificate.public_bytes(serialization.Encoding.PEM)
    temporary = path.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as target:
        target.write(raw)
    temporary.replace(path)
