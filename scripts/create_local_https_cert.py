"""Create local HTTPS certificate files for Codex Study Hub.

The script writes an ignored local CA and server certificate under data/https/.
It does not trust the CA automatically unless --trust-windows-current-user is passed.
"""

import argparse
import ipaddress
import os
import socket
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "https"


def local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def host_san(value):
    try:
        return x509.IPAddress(ipaddress.ip_address(value))
    except ValueError:
        return x509.DNSName(value)


def private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def write_private_key(path, key):
    path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )


def write_cert(path, cert):
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def build_ca(ca_key):
    now = datetime.now(timezone.utc)
    subject = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Codex Study Hub Local"),
            x509.NameAttribute(NameOID.COMMON_NAME, "Codex Study Hub Local CA"),
        ]
    )
    return (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                key_encipherment=False,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(ca_key, hashes.SHA256())
    )


def build_server_cert(server_key, ca_key, ca_cert, hosts):
    now = datetime.now(timezone.utc)
    subject = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Codex Study Hub Local"),
            x509.NameAttribute(NameOID.COMMON_NAME, hosts[0]),
        ]
    )
    return (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=397))
        .add_extension(x509.SubjectAlternativeName([host_san(host) for host in hosts]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=True,
                key_cert_sign=False,
                crl_sign=False,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )


def unique_hosts(values):
    seen = set()
    hosts = []
    for value in values:
        value = value.strip()
        if value and value not in seen:
            seen.add(value)
            hosts.append(value)
    return hosts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT))
    parser.add_argument("--host", action="append", default=[])
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--trust-windows-current-user", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ca_key_path = out_dir / "codex-local-ca-key.pem"
    ca_cert_path = out_dir / "codex-local-ca.pem"
    server_key_path = out_dir / "codex-local-server-key.pem"
    server_cert_path = out_dir / "codex-local-server.pem"

    targets = [*args.host, local_ip(), "127.0.0.1", "localhost"]
    hosts = unique_hosts(targets)

    outputs = [ca_key_path, ca_cert_path, server_key_path, server_cert_path]
    existing = [str(path) for path in outputs if path.exists()]
    if existing and not args.force:
        raise SystemExit(
            "Certificate files already exist. Re-run with --force to replace them:\n"
            + "\n".join(existing)
        )

    ca_key = private_key()
    server_key = private_key()
    ca_cert = build_ca(ca_key)
    server_cert = build_server_cert(server_key, ca_key, ca_cert, hosts)

    write_private_key(ca_key_path, ca_key)
    write_cert(ca_cert_path, ca_cert)
    write_private_key(server_key_path, server_key)
    write_cert(server_cert_path, server_cert)

    print("Created local HTTPS files:")
    for path in outputs:
        print(f"  {path}")
    print()
    print("Add these to .env on the Hub computer:")
    print(f"CODEX_HTTPS_CERT_FILE={os.path.relpath(server_cert_path, ROOT)}")
    print(f"CODEX_HTTPS_KEY_FILE={os.path.relpath(server_key_path, ROOT)}")
    print(f"CODEX_PUBLIC_BASE_URL=https://{hosts[0]}:8000")
    print()
    print("To trust this cert in Chrome/Edge for the current Windows user:")
    print(f'certutil -user -addstore Root "{ca_cert_path}"')

    if args.trust_windows_current_user:
        subprocess.run(
            ["certutil", "-user", "-addstore", "Root", str(ca_cert_path)],
            check=True,
        )


if __name__ == "__main__":
    main()
