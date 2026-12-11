#!/usr/bin/env python3
"""Extend the expiration date of Swiftgram's fake provisioning profiles and re-sign them
with the bundled self-signed certificate (build-system/fake-codesigning/certs/SelfSigned.p12).

Usage: refresh_fake_profiles.py <telegram-ios source dir> [expiration, default 2030-10-01T00:00:00Z]
"""
import os
import subprocess
import sys
import tempfile

source_dir = os.path.abspath(sys.argv[1])
expiration = sys.argv[2] if len(sys.argv) > 2 else '2030-10-01T00:00:00Z'

sys.path.insert(0, os.path.join(source_dir, 'build-system', 'Make'))
import GenerateProfiles  # noqa: E402

certs_path = os.path.join(source_dir, 'build-system', 'fake-codesigning', 'certs')
profiles_path = os.path.join(source_dir, 'build-system', 'fake-codesigning', 'profiles')
p12_path = os.path.join(certs_path, 'SelfSigned.p12')

certificate_data = GenerateProfiles.get_certificate_base64_from_p12(p12_path, '')
signing_identity = GenerateProfiles.get_signing_identity_from_p12(p12_path, '')
if not signing_identity:
    sys.exit('Could not read signing identity from ' + p12_path)
print('Signing identity:', signing_identity)

keychain = GenerateProfiles.setup_temp_keychain(p12_path, '')
try:
    for name in sorted(os.listdir(profiles_path)):
        if not name.endswith('.mobileprovision'):
            continue
        path = os.path.join(profiles_path, name)
        plist_text = subprocess.check_output(['security', 'cms', '-D', '-i', path]).decode('utf-8')
        fd, plist_file = tempfile.mkstemp(suffix='.plist')
        with os.fdopen(fd, 'w') as f:
            f.write(plist_text)
        subprocess.check_call(['plutil', '-replace', 'ExpirationDate', '-date', expiration, plist_file])
        subprocess.call(['plutil', '-remove', 'DER-Encoded-Profile', plist_file])
        subprocess.check_call(['security', 'cms', '-S', '-k', keychain, '-N', signing_identity,
                               '-i', plist_file, '-o', path])
        os.unlink(plist_file)
        print('Refreshed', name)
finally:
    GenerateProfiles.cleanup_temp_keychain(keychain)
