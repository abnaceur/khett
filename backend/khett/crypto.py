from pathlib import Path
from cryptography.fernet import Fernet
from django.conf import settings

def cipher():
    return Fernet(Path(settings.KHETT_EVIDENCE_KEY_FILE).read_bytes().strip())

def write_evidence(evidence, data):
    path = Path(settings.KHETT_STORAGE) / str(evidence.organization_id)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    (path / str(evidence.id)).write_bytes(cipher().encrypt(data))

def read_evidence(evidence):
    return cipher().decrypt((Path(settings.KHETT_STORAGE) / str(evidence.organization_id) / str(evidence.id)).read_bytes())
