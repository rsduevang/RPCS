"""Verified HTTPS for RPCS's explicitly requested online features."""
import ssl
import sys

try:
    import certifi
except ImportError:
    certifi = None


def create_context():
    """Use the platform trust store plus the packaged public CA bundle."""
    context = ssl.create_default_context()
    if certifi is not None:
        context.load_verify_locations(cafile=certifi.where())
    if sys.platform == "win32" and hasattr(ssl, "enum_certificates"):
        roots = set()
        try:
            certificates = ssl.enum_certificates("ROOT")
        except OSError:
            certificates = []
        for certificate, encoding, trust in certificates:
            if encoding == "x509_asn" and (trust is True or (isinstance(trust, (set, frozenset)) and ssl.Purpose.SERVER_AUTH.oid in trust)):
                roots.add(certificate)
        if roots:
            context.load_verify_locations(cadata="".join(ssl.DER_cert_to_PEM_cert(cert) for cert in roots))
    return context
