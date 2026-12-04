"""HTTPS for remote access on a home network, with this machine's own certificate authority.

Asked for as "how can we handle plain HTTP over LAN?". Remote access spoke plain HTTP, so a password and
the session cookie crossed the Wi-Fi readable by anyone on it. With `remote.https` on:

- **This computer keeps plain HTTP on loopback** (`http://127.0.0.1:<port>`): nothing crosses a network
  there, and the desktop's own browser has no certificate to trust.
- **Every other machine reaches HTTPS on its own port** (`remote.https_port`, 8443 by default), and the
  plain port is no longer on the network at all. A phone that types the old address gets nothing rather
  than a page that would take its password in the clear.
- **The certificate is signed by a CA made on this machine** (`pki/web-ca.*`, 0600, never leaving the
  home). A phone trusts it once: it downloads `/bento-ca.crt` and checks the fingerprint this machine's
  own screen shows (`ca_fp`) before installing it. A download over the network could be swapped, which is
  why the fingerprint is the proof, not the download.
- **The server certificate names every way the machine is reached** (its name, `<name>.local`, its LAN
  and Tailscale addresses, `remote.allowed_hosts`), and is made again when that list changes or it is
  within `RENEW_DAYS` of its end. 397 days, the most Apple's devices accept.

A real certificate from a public CA (Tailscale's `tailscale cert`, a reverse proxy) is still the better
road for the internet; the docs say so.

Stdlib and `cryptography` only, no HTTP or asyncio.
"""
from __future__ import annotations

import datetime
import hashlib
import ipaddress
import json
import os
import socket
from pathlib import Path

DEFAULT_PORT = 8443
CERT_DAYS = 397
RENEW_DAYS = 30


def pki_dir() -> Path:
    from . import config as cfgmod
    return Path(cfgmod.AGENTOS_HOME) / "pki"


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def fingerprint(pem: str) -> str:
    """SHA-256 of the certificate, in the colon pairs a phone's certificate screen shows."""
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    der = x509.load_pem_x509_certificate(pem.encode()).public_bytes(serialization.Encoding.DER)
    h = hashlib.sha256(der).hexdigest().upper()
    return ":".join(h[i:i + 2] for i in range(0, len(h), 2))


def port(cfg: dict) -> int:
    try:
        p = int(((cfg or {}).get("remote") or {}).get("https_port") or DEFAULT_PORT)
        return p if 1 <= p <= 65535 else DEFAULT_PORT
    except (TypeError, ValueError):
        return DEFAULT_PORT


def on(cfg: dict) -> bool:
    return bool(((cfg or {}).get("remote") or {}).get("https"))


def names(cfg: dict) -> tuple[list[str], list[str]]:
    """(host names, addresses) the certificate must name: every way somebody reaches this machine."""
    from . import remote as remotemod
    host = (socket.gethostname() or "bento").lower()
    dns = ["localhost", host]
    if not host.endswith(".local"):
        dns.append(host.split(".")[0] + ".local")
    for h in ((cfg or {}).get("remote") or {}).get("allowed_hosts") or []:
        h = str(h).strip().lower()
        if h and h != "*" and not h.startswith("*."):
            try:
                ipaddress.ip_address(h)
            except ValueError:
                dns.append(h)
    ips = ["127.0.0.1", "::1"]
    for a in remotemod.lan_addresses(port(cfg)):
        ip = a.split("//", 1)[-1].rsplit(":", 1)[0].strip("[]")
        try:
            ipaddress.ip_address(ip)
            ips.append(ip)
        except ValueError:
            pass
    ips += local_addresses()
    return sorted(set(dns)), sorted(set(ips))


def local_addresses() -> list[str]:
    """Every address this machine holds on its networks (a Tailscale address too), read without root.
    `hostname -I` on Linux; elsewhere what the name resolves to."""
    import shutil
    import subprocess
    out: list[str] = []
    if shutil.which("hostname"):
        try:
            r = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3)
            out += r.stdout.split() if r.returncode == 0 else []
        except (OSError, subprocess.SubprocessError):
            pass
    if not out:
        try:
            out += [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None)]
        except OSError:
            pass
    good = []
    for a in out:
        try:
            ip = ipaddress.ip_address(a.split("%")[0])
        except ValueError:
            continue
        if not ip.is_loopback and not ip.is_link_local:
            good.append(str(ip))
    return good


def ensure_ca() -> dict:
    """This machine's web CA, made once. Its key never leaves the home."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    d = pki_dir()
    crt, key = d / "web-ca.crt", d / "web-ca.key"
    if not (crt.exists() and key.exists()):
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
        now = datetime.datetime.now(datetime.timezone.utc)
        k = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,
                                             f"Bento on {(socket.gethostname() or 'this machine')[:40]}"),
                          x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Bento Box AI (this machine only)")])
        ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
              .public_key(k.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - datetime.timedelta(minutes=5))
              .not_valid_after(now + datetime.timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True,
                                           content_commitment=False, key_encipherment=False,
                                           data_encipherment=False, key_agreement=False,
                                           encipher_only=False, decipher_only=False), critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(k.public_key()), critical=False)
              .sign(k, hashes.SHA256()))
        pem, raw, nope = serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        _write_private(key, k.private_bytes(pem, raw, nope))
        crt.write_bytes(ca.public_bytes(pem))
    text = crt.read_text()
    return {"crt": str(crt), "key": str(key), "pem": text, "fp": fingerprint(text)}


def ensure_cert(cfg: dict) -> dict:
    """The server certificate for the names this machine is reached by, made again when they change
    or it nears its end. Returns {crt, key, names, ips, until}."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    ca = ensure_ca()
    d = pki_dir()
    crt, key, meta = d / "web.crt", d / "web.key", d / "web.json"
    dns, ips = names(cfg)
    now = datetime.datetime.now(datetime.timezone.utc)
    want = {"dns": dns, "ips": ips, "ca": ca["fp"]}
    try:
        have = json.loads(meta.read_text())
        fresh = (crt.exists() and key.exists() and {k: have.get(k) for k in want} == want
                 and float(have.get("until") or 0) - now.timestamp() > RENEW_DAYS * 86400)
    except (OSError, ValueError):
        fresh = False
    if not fresh:
        ca_key = serialization.load_pem_private_key(Path(ca["key"]).read_bytes(), None)
        ca_crt = x509.load_pem_x509_certificate(ca["pem"].encode())
        k = ec.generate_private_key(ec.SECP256R1())
        until = now + datetime.timedelta(days=CERT_DAYS)
        sans = [x509.DNSName(n) for n in dns] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
        cert = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, dns[1] if len(dns) > 1 else dns[0])]))
                .issuer_name(ca_crt.subject).public_key(k.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(until)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.SubjectAlternativeName(sans), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_crt.public_key()), critical=False)
                .sign(ca_key, hashes.SHA256()))
        pem, raw, nope = serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        _write_private(key, k.private_bytes(pem, raw, nope))
        crt.write_bytes(cert.public_bytes(pem))
        meta.write_text(json.dumps({**want, "until": until.timestamp()}))
    m = json.loads(meta.read_text())
    return {"crt": str(crt), "key": str(key), "names": m["dns"], "ips": m["ips"], "until": m["until"]}


def status(cfg: dict) -> dict:
    """What the page and the terminal show: on or off, the port, and the CA's fingerprint to check."""
    out = {"on": on(cfg), "port": port(cfg), "ca_fp": "", "names": [], "ips": [], "until": 0}
    ca = pki_dir() / "web-ca.crt"
    if ca.exists():
        out["ca_fp"] = fingerprint(ca.read_text())
    meta = pki_dir() / "web.json"
    if meta.exists():
        try:
            m = json.loads(meta.read_text())
            out.update(names=m.get("dns") or [], ips=m.get("ips") or [], until=m.get("until") or 0)
        except ValueError:
            pass
    return out
