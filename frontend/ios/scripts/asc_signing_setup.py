#!/usr/bin/env python3
"""One-time (yearly) iOS signing setup through the App Store Connect API.

Registers the App IDs, enables their capabilities, creates an Apple Distribution
certificate and App Store provisioning profiles, and writes everything the
TestFlight workflow needs into --out (keep that directory OUT of the repo):

  dist.p12 / dist.p12.password   signing identity (key never leaves this machine + GH secrets)
  Runner.mobileprovision         com.getfafo.app
  FafoTimer.mobileprovision      com.getfafo.app.FafoTimer

Re-run safely: reuses the certificate already in --out while Apple still lists
it, and recreates the profiles (needed after adding a capability or on expiry).

  pip install pyjwt cryptography requests
  python asc_signing_setup.py --key-id ABC123 --issuer <uuid> --p8 AuthKey_ABC123.p8 --out ~/.fafo-ios-signing
"""
import argparse, base64, json, os, secrets, sys, time
from pathlib import Path

import jwt, requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

API = 'https://api.appstoreconnect.apple.com/v1'
APP_IDS = {  # target -> (bundle id, display name, capabilities)
    'Runner': ('com.getfafo.app', 'Fafo', ['PUSH_NOTIFICATIONS', 'ASSOCIATED_DOMAINS']),
    'FafoTimer': ('com.getfafo.app.FafoTimer', 'Fafo Timer', []),
}
PROFILE_NAME = '{} App Store CI'  # .format(target); the workflow maps targets to these names


class ASC:
    def __init__(self, key_id, issuer, p8):
        self.key_id, self.issuer, self.p8 = key_id, issuer, Path(p8).read_text()

    def _h(self):
        now = int(time.time())
        tok = jwt.encode({'iss': self.issuer, 'iat': now, 'exp': now + 900, 'aud': 'appstoreconnect-v1'},
                         self.p8, algorithm='ES256', headers={'kid': self.key_id, 'typ': 'JWT'})
        return {'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json'}

    def req(self, method, path, **kw):
        r = requests.request(method, path if path.startswith('http') else API + path, headers=self._h(), timeout=60, **kw)
        if r.status_code >= 400:
            sys.exit(f'{method} {path} -> {r.status_code}\n{r.text}')
        return r.json() if r.content else {}


def ensure_bundle_id(asc, ident, name):
    found = [d for d in asc.req('GET', '/bundleIds', params={'filter[identifier]': ident, 'limit': 200})['data']
             if d['attributes']['identifier'] == ident]
    if found:
        print(f'  App ID {ident}: exists')
        return found[0]['id']
    print(f'  App ID {ident}: registering')
    return asc.req('POST', '/bundleIds', json={'data': {'type': 'bundleIds', 'attributes': {
        'identifier': ident, 'name': name, 'platform': 'IOS'}}})['data']['id']


def ensure_capabilities(asc, bid, caps):
    have = {c['attributes']['capabilityType'] for c in asc.req('GET', f'/bundleIds/{bid}/bundleIdCapabilities')['data']}
    for cap in caps:
        if cap in have:
            continue
        print(f'    enabling {cap}')
        asc.req('POST', '/bundleIdCapabilities', json={'data': {'type': 'bundleIdCapabilities',
            'attributes': {'capabilityType': cap},
            'relationships': {'bundleId': {'data': {'type': 'bundleIds', 'id': bid}}}}})


def ensure_certificate(asc, out):
    key_f, cert_f = out / 'dist.key.pem', out / 'dist.cert.json'
    if key_f.exists() and cert_f.exists():
        cid = json.loads(cert_f.read_text())['id']
        live = {c['id'] for c in asc.req('GET', '/certificates', params={'filter[certificateType]': 'DISTRIBUTION', 'limit': 200})['data']}
        if cid in live:
            print(f'  Distribution certificate {cid}: reusing')
            return cid, serialization.load_pem_private_key(key_f.read_bytes(), None), x509.load_der_x509_certificate(
                base64.b64decode(json.loads(cert_f.read_text())['content']))
    print('  Distribution certificate: creating')
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    csr = x509.CertificateSigningRequestBuilder().subject_name(x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, 'Fafo CI'), x509.NameAttribute(NameOID.COUNTRY_NAME, 'US')])).sign(key, hashes.SHA256())
    data = asc.req('POST', '/certificates', json={'data': {'type': 'certificates', 'attributes': {
        'certificateType': 'DISTRIBUTION',
        'csrContent': csr.public_bytes(serialization.Encoding.PEM).decode()}}})['data']
    key_f.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    key_f.chmod(0o600)
    cert_f.write_text(json.dumps({'id': data['id'], 'content': data['attributes']['certificateContent']}))
    return data['id'], key, x509.load_der_x509_certificate(base64.b64decode(data['attributes']['certificateContent']))


def write_p12(out, key, cert):
    pw = secrets.token_urlsafe(24)
    # macOS `security import` rejects OpenSSL-3 style AES/PBKDF2 p12s; use the legacy 3DES/SHA1 format.
    enc = (serialization.PrivateFormat.PKCS12.encryption_builder().kdf_rounds(50000)
           .key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC).hmac_hash(hashes.SHA1()).build(pw.encode()))
    (out / 'dist.p12').write_bytes(pkcs12.serialize_key_and_certificates(b'Fafo CI', key, cert, None, enc))
    (out / 'dist.p12.password').write_text(pw)
    for f in ('dist.p12', 'dist.p12.password'):
        (out / f).chmod(0o600)


def recreate_profile(asc, out, target, bid, cert_id):
    name = PROFILE_NAME.format(target)
    for p in asc.req('GET', '/profiles', params={'filter[name]': name, 'limit': 200})['data']:
        if p['attributes']['name'] == name:
            asc.req('DELETE', f"/profiles/{p['id']}")
    data = asc.req('POST', '/profiles', json={'data': {'type': 'profiles',
        'attributes': {'name': name, 'profileType': 'IOS_APP_STORE'},
        'relationships': {'bundleId': {'data': {'type': 'bundleIds', 'id': bid}},
                          'certificates': {'data': [{'type': 'certificates', 'id': cert_id}]}}}})['data']
    (out / f'{target}.mobileprovision').write_bytes(base64.b64decode(data['attributes']['profileContent']))
    print(f"  Profile '{name}': created (expires {data['attributes']['expirationDate'][:10]})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--key-id', required=True); ap.add_argument('--issuer', required=True)
    ap.add_argument('--p8', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    out = Path(os.path.expanduser(a.out)); out.mkdir(parents=True, exist_ok=True); out.chmod(0o700)
    asc = ASC(a.key_id, a.issuer, a.p8)

    print('App IDs')
    bids = {}
    for target, (ident, name, caps) in APP_IDS.items():
        bids[target] = ensure_bundle_id(asc, ident, name)
        ensure_capabilities(asc, bids[target], caps)
    print('Certificate')
    cert_id, key, cert = ensure_certificate(asc, out)
    write_p12(out, key, cert)
    print('Profiles')
    for target, bid in bids.items():
        recreate_profile(asc, out, target, bid, cert_id)
    print(f'\nDone -> {out}')


if __name__ == '__main__':
    main()
