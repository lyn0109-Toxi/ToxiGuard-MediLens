"""Validated HTTPS using the mobile server's macOS trust configuration."""

import os
from pathlib import Path
import ssl
import sys
from urllib.request import HTTPSHandler, build_opener as _build_opener


def build_opener(*handlers):
    # Match mobile/server/index.mjs without changing global TLS settings.
    # Python.org macOS installs can omit their CA bundle. Keep explicit user
    # certificate configuration and otherwise use macOS's trusted CA file.
    trusted = Path('/etc/ssl/cert.pem')
    if (sys.platform == 'darwin' and not os.environ.get('SSL_CERT_FILE')
            and not os.environ.get('SSL_CERT_DIR') and trusted.is_file()):
        context = ssl.create_default_context(cafile=str(trusted))
        return _build_opener(*handlers, HTTPSHandler(context=context))
    return _build_opener(*handlers)
