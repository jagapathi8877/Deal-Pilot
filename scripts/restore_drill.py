"""Export private DealPilot schemas and verify a restore in a disposable, network-isolated PostgreSQL container."""
from datetime import datetime,timezone
from pathlib import Path
import os,secrets,subprocess,time
from uuid import uuid4
import psycopg
from psycopg.conninfo import conninfo_to_dict
from env_support import ROOT,settings

def run():
    dsn=settings()['DATABASE_URL']
    info=conninfo_to_dict(dsn)
    dest=ROOT/'work/private-backups'
    dest.mkdir(exist_ok=True,parents=True)
    filename=datetime.now(timezone.utc).strftime('dealpilot-%Y%m%dT%H%M%SZ.dump')
    db_env={**os.environ,'PGHOST':info['host'],'PGPORT':str(info.get('port',5432)),'PGUSER':info['user'],'PGDATABASE':info.get('dbname','postgres'),'PGPASSWORD':info['password'],'PGSSLMODE':'require'}
    flags=[v for k in ('PGHOST','PGPORT','PGUSER','PGDATABASE','PGPASSWORD','PGSSLMODE') for v in ('-e',k)]
    image='pgvector/pgvector:pg17'
    subprocess.run(['docker','run','--rm',*flags,'-v',f'{dest}:/backup',image,'pg_dump','--no-owner','--no-acl','--schema=dealpilot','--schema=dealpilot_checkpoints','--schema=dealpilot_gateway','--format=custom','--file=/backup/'+filename],env=db_env,check=True,timeout=180)
    with psycopg.connect(dsn) as db:
        ids=[str(row[0]) for row in db.execute('select id from dealpilot.users')]
        counts=db.execute('select (select count(*) from dealpilot.venues),(select count(*) from dealpilot.vendor_rates)').fetchone()
    name='dealpilot-restore-'+uuid4().hex[:12]
    subprocess.run(['docker','run','--rm','-d','--network','none','--name',name,'-e','POSTGRES_PASSWORD','-v',f'{dest}:/backup:ro',image],env={**os.environ,'POSTGRES_PASSWORD':secrets.token_hex(32)},check=True,stdout=subprocess.DEVNULL)
    def cmd(*args,**kwargs):
        return subprocess.run(['docker','exec','-i',name,*args],check=True,timeout=120,**kwargs)
    try:
        for _ in range(45):
            try:
                cmd('pg_isready','-U','postgres',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                break
            except subprocess.CalledProcessError:time.sleep(1)
        sql="""create schema extensions;create extension vector with schema extensions;create extension btree_gist with schema extensions;
        create schema auth;create table auth.users(id uuid primary key);create function auth.uid() returns uuid language sql as 'select null::uuid';
        create schema realtime;create function realtime.send(jsonb,text,text,boolean) returns void language sql as 'select';
        create role dealpilot_intake;create role authenticated;"""
        sql+=''.join("insert into auth.users values('"+i+"');" for i in ids)
        cmd('psql','-U','postgres','-v','ON_ERROR_STOP=1',input=sql.encode(),stdout=subprocess.DEVNULL)
        cmd('pg_restore','-U','postgres','-d','postgres','--no-owner','--no-acl','--exit-on-error','/backup/'+filename)
        restored=cmd('psql','-U','postgres','-Atc','select (select count(*) from dealpilot.venues),(select count(*) from dealpilot.vendor_rates)',capture_output=True).stdout.decode().strip()
        assert restored=='|'.join(map(str,counts))
        print('PASS: restored private business and checkpoint schemas in isolated PostgreSQL; venue/rate counts',restored)
        print('Private archive:',dest/filename)
    finally:
        subprocess.run(['docker','stop',name],check=True,stdout=subprocess.DEVNULL)
if __name__=='__main__':run()
