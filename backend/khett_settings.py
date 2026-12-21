import os
from pathlib import Path
# Read mounted secrets before upstream settings initialize.
for key in ['DJANGO_SECRET_KEY', 'POSTGRES_PASSWORD']:
    path = os.environ.get(key + '_FILE')
    if path:
        os.environ[key] = Path(path).read_text().strip()
from ciso_assistant.settings import *
INSTALLED_APPS = [*INSTALLED_APPS, 'khett']
ROOT_URLCONF = 'khett_urls'
KHETT_EVIDENCE_KEY_FILE = os.environ.get('KHETT_EVIDENCE_KEY_FILE', '/run/secrets/evidence_key')
KHETT_STORAGE = os.environ.get('KHETT_STORAGE', '/code/db/khett')
KHETT_ANALYZER_URL = os.environ.get('KHETT_ANALYZER_URL', 'http://analyzer:8010')
KHETT_SERVICE_TOKEN_FILE = os.environ.get('KHETT_SERVICE_TOKEN_FILE', '/run/secrets/service_token')
DATA_UPLOAD_MAX_MEMORY_SIZE = 25 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
if os.environ.get('KHETT_PRODUCTION') == 'true':
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Upstream resolves the settings package and accesses its .settings attribute.
# This module is a flat overlay, so expose the same compatibility shape.
import sys
settings = sys.modules[__name__]
