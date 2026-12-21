"""Restore an encrypted backup into an isolated verification database; never replace live data."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import uuid

root=Path(__file__).resolve().parents[1]
os.chdir(root)
archive=Path(sys.argv[1]).resolve()
compose=['docker','compose','exec','-T','postgres']
def run(args,**kwargs):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs).stdout

def query(db,sql):
    return run(compose+['psql','-U','khett','-d',db,'-Atc',sql]).decode().strip()

os.umask(0o077)
with tempfile.TemporaryDirectory(dir=root/'.runtime',prefix='verify-restore-') as tmp:
    data=run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(root/'.secrets/backup_key'),'--decrypt',str(archive)])
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar: tar.extractall(tmp,filter='data')
    db='verify_'+uuid.uuid4().hex[:16]
    run(compose+['createdb','-U','khett',db])
    try:
        with open(Path(tmp)/'database.dump','rb') as stream:
            run(compose+['pg_restore','-U','khett','-d',db,'--no-owner','--exit-on-error'],stdin=stream)
        counts=query(db,"SELECT json_build_object('organizations',(SELECT count(*) FROM khett_organization),'controls',(SELECT count(*) FROM khett_control),'evidence',(SELECT count(*) FROM khett_evidence),'findings',(SELECT count(*) FROM khett_finding));")
        restored=json.loads(counts)
        assert restored['organizations']>=2 and restored['controls']>=48 and restored['evidence']>=8
        rows=json.loads(query(db,"SELECT json_agg(json_build_object('id',id,'org',organization_id,'sha256',sha256)) FROM khett_evidence;"))
        with tarfile.open(Path(tmp)/'evidence.tar.gz','r:gz') as tar: tar.extractall(tmp,filter='data')
        # Use the deployed backend's cryptography package without exposing key values.
        script="""import hashlib,json,sys
from cryptography.fernet import Fernet
p=json.load(sys.stdin); f=Fernet(p['key'].encode())
for row in p['files']:
 assert hashlib.sha256(f.decrypt(bytes.fromhex(row['ciphertext']))).hexdigest()==row['sha256']
print('Restored encrypted evidence hashes verified:',len(p['files']))
"""
        payload={'key':(Path(tmp)/'evidence_key').read_text().strip(),'files':[{'ciphertext':(Path(tmp)/'db/khett'/r['org']/r['id']).read_bytes().hex(),'sha256':r['sha256']} for r in rows]}
        result=run(['docker','compose','run','--rm','--no-deps','--entrypoint','python','backend','-c',script],input=json.dumps(payload).encode())
        print('Isolated database restoration verified:',restored)
        print(result.decode().strip())
    finally:
        run(compose+['dropdb','-U','khett',db])
