"""Voz Ciudadana API MVP. Email-verified accounts only; NOT official citizen identity verification."""
import os, sqlite3, hashlib, hmac, secrets, time, json, smtplib, ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, EmailStr, Field

DB = os.getenv('VC_DB', 'vozciudadana.db')
DEV = os.getenv('VC_DEV_MODE', '1') == '1'
ADMIN_KEY = os.getenv('VC_ADMIN_KEY', '')
SMTP_HOST = os.getenv('VC_SMTP_HOST', '')
SMTP_PORT = int(os.getenv('VC_SMTP_PORT', '587'))
SMTP_USER = os.getenv('VC_SMTP_USER', '')
SMTP_PASSWORD = os.getenv('VC_SMTP_PASSWORD', '')
SMTP_FROM = os.getenv('VC_SMTP_FROM', SMTP_USER)
PUBLIC_BASE_URL = os.getenv('VC_PUBLIC_BASE_URL', 'http://127.0.0.1:8000')
SECRET = os.getenv('VC_SECRET')
if not SECRET or len(SECRET) < 32:
    if not DEV:
        raise RuntimeError('VC_SECRET must be set to a random secret of at least 32 characters in production')
    SECRET = 'development-only-change-me-32-chars-minimum'
app = FastAPI(title='Voz Ciudadana API', version='0.1.0', description='MVP no oficial. Correo verificado no equivale a identidad ciudadana verificada.')

@contextmanager
def db():
    con=sqlite3.connect(DB, timeout=15)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try: yield con; con.commit()
    finally: con.close()

def init():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,pwhash TEXT NOT NULL,salt TEXT NOT NULL,email_verified INTEGER NOT NULL DEFAULT 0,created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS verify_tokens(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS reset_tokens(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,starts INTEGER NOT NULL,ends INTEGER NOT NULL,created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS votes(user_id TEXT NOT NULL REFERENCES users(id),proposal_id TEXT NOT NULL REFERENCES proposals(id),choice TEXT NOT NULL CHECK(choice IN ('favor','contra','blanco')),created INTEGER NOT NULL,PRIMARY KEY(user_id,proposal_id));
        CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,at INTEGER NOT NULL,event TEXT NOT NULL,subject_hash TEXT NOT NULL,payload TEXT NOT NULL,prev_hash TEXT NOT NULL,entry_hash TEXT NOT NULL);
        ''')
init()

def now(): return int(time.time())
def norm_email(e): return e.strip().lower()
def pw_hash(p,s): return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),310000).hex()
def token_hash(t): return hashlib.sha256(t.encode()).hexdigest()
def audit(c,event,subject,payload):
    row=c.execute('SELECT entry_hash FROM audit ORDER BY seq DESC LIMIT 1').fetchone()
    prev=row['entry_hash'] if row else '0'*64
    at=now(); subj=hashlib.sha256(subject.encode()).hexdigest()
    body=json.dumps({'at':at,'event':event,'subject_hash':subj,'payload':payload,'prev_hash':prev},sort_keys=True,separators=(',',':'))
    digest=hashlib.sha256(body.encode()).hexdigest()
    c.execute('INSERT INTO audit(at,event,subject_hash,payload,prev_hash,entry_hash) VALUES(?,?,?,?,?,?)',(at,event,subj,json.dumps(payload,sort_keys=True),prev,digest))
def sign(payload):
    import base64
    raw=json.dumps(payload,separators=(',',':')).encode(); enc=lambda b:base64.urlsafe_b64encode(b).rstrip(b'=').decode()
    body=enc(raw); sig=hmac.new(SECRET.encode(),body.encode(),hashlib.sha256).digest()
    return body+'.'+enc(sig)
def auth(authorization: str|None=Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Falta token de sesión')
    import base64
    try:
        body,sig=authorization[7:].split('.',1); expected=hmac.new(SECRET.encode(),body.encode(),hashlib.sha256).digest()
        got=base64.urlsafe_b64decode(sig+'='*((4-len(sig)%4)%4))
        if not hmac.compare_digest(expected,got): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(body+'='*((4-len(body)%4)%4)))
        if data['exp']<now(): raise ValueError()
        with db() as c: u=c.execute('SELECT id,email,email_verified FROM users WHERE id=?',(data['sub'],)).fetchone()
        if not u: raise ValueError()
        return dict(u)
    except Exception: raise HTTPException(401,'Token inválido o caducado')

class Register(BaseModel): email: EmailStr; password: str=Field(min_length=12,max_length=128)
class Login(BaseModel): email: EmailStr; password: str
class CastVote(BaseModel): proposal_id: str; choice: str
class ProposalInput(BaseModel):
    title: str=Field(min_length=5,max_length=160)
    description: str=Field(min_length=10,max_length=5000)
    starts: int
    ends: int
class PasswordResetRequest(BaseModel): email: EmailStr
class PasswordResetComplete(BaseModel): token: str=Field(min_length=20,max_length=200); new_password: str=Field(min_length=12,max_length=128)

def send_mail(to: str, subject: str, body: str):
    if not (SMTP_HOST and SMTP_USER and SMTP_PASSWORD and SMTP_FROM):
        if DEV: return False
        raise HTTPException(503, 'El servicio de correo no está configurado')
    msg=EmailMessage(); msg['From']=SMTP_FROM; msg['To']=to; msg['Subject']=subject; msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.starttls(context=ssl.create_default_context()); server.login(SMTP_USER, SMTP_PASSWORD); server.send_message(msg)
    except Exception:
        raise HTTPException(503, 'No se pudo enviar el correo; inténtalo más tarde')
    return True

def require_admin(key: str | None=Header(default=None, alias='X-Admin-Key')):
    if not ADMIN_KEY or not key or not hmac.compare_digest(key, ADMIN_KEY):
        raise HTTPException(403, 'Acceso de administración no autorizado')

@app.get('/health')
def health(): return {'status':'ok','mode':'development' if DEV else 'production','identity_verification':'NOT_IMPLEMENTED'}

@app.post('/auth/register')
def register(x:Register):
    email=norm_email(str(x.email)); salt=secrets.token_hex(16); uid=secrets.token_urlsafe(18); raw=secrets.token_urlsafe(32)
    with db() as c:
        try: c.execute('INSERT INTO users(id,email,pwhash,salt,created) VALUES(?,?,?,?,?)',(uid,email,pw_hash(x.password,salt),salt,now()))
        except sqlite3.IntegrityError: raise HTTPException(409,'Ya existe una cuenta con ese correo')
        c.execute('INSERT INTO verify_tokens(token_hash,user_id,expires) VALUES(?,?,?)',(token_hash(raw),uid,now()+1800))
        audit(c,'account_registered',uid,{'channel':'email'})
    sent=send_mail(email, 'Verifica tu cuenta de Voz Ciudadana', f'Para verificar tu correo, abre: {PUBLIC_BASE_URL}/verify?token={raw}\nEl enlace caduca en 30 minutos.')
    # Development-only token makes local testing possible without a mail provider.
    return {'message':'Cuenta creada; verifica el correo para activar el acceso.','dev_verification_token':raw if DEV and not sent else None}

@app.post('/auth/verify')
def verify(token:str):
    with db() as c:
        row=c.execute('SELECT user_id,expires FROM verify_tokens WHERE token_hash=?',(token_hash(token),)).fetchone()
        if not row or row['expires']<now(): raise HTTPException(400,'Enlace inválido o caducado')
        c.execute('UPDATE users SET email_verified=1 WHERE id=?',(row['user_id'],)); c.execute('DELETE FROM verify_tokens WHERE user_id=?',(row['user_id'],))
        audit(c,'email_verified',row['user_id'],{})
    return {'verified':True}

@app.post('/auth/login')
def login(x:Login):
    with db() as c: u=c.execute('SELECT * FROM users WHERE email=?',(norm_email(str(x.email)),)).fetchone()
    if not u or not hmac.compare_digest(pw_hash(x.password,u['salt']),u['pwhash']): raise HTTPException(401,'Correo o contraseña incorrectos')
    if not u['email_verified']: raise HTTPException(403,'Verifica primero tu correo')
    t=sign({'sub':u['id'],'exp':now()+3600})
    return {'access_token':t,'token_type':'bearer','expires_in':3600,'identity_status':'email_verified_only'}

@app.get('/proposals')
def proposals():
    with db() as c: rows=c.execute('SELECT id,title,description,starts,ends FROM proposals ORDER BY starts DESC').fetchall()
    return [dict(r) for r in rows]

@app.post('/auth/password-reset/request')
def request_password_reset(x: PasswordResetRequest):
    email=norm_email(str(x.email))
    with db() as c:
        u=c.execute('SELECT id FROM users WHERE email=?',(email,)).fetchone()
        if u:
            raw=secrets.token_urlsafe(32)
            c.execute('INSERT INTO reset_tokens(token_hash,user_id,expires) VALUES(?,?,?)',(token_hash(raw),u['id'],now()+1800))
            audit(c,'password_reset_requested',u['id'],{})
    # Same response whether the account exists or not, to reduce account enumeration.
    if u:
        sent=send_mail(email,'Restablece tu contraseña de Voz Ciudadana',f'Solicita el restablecimiento: {PUBLIC_BASE_URL}/reset-password?token={raw}\nEl enlace caduca en 30 minutos.')
    else: sent=False
    return {'message':'Si existe una cuenta con ese correo, recibirás instrucciones.','dev_reset_token':raw if DEV and u and not sent else None}

@app.post('/auth/password-reset/complete')
def complete_password_reset(x: PasswordResetComplete):
    with db() as c:
        row=c.execute('SELECT user_id,expires FROM reset_tokens WHERE token_hash=?',(token_hash(x.token),)).fetchone()
        if not row or row['expires']<now(): raise HTTPException(400,'Enlace inválido o caducado')
        salt=secrets.token_hex(16)
        c.execute('UPDATE users SET pwhash=?,salt=? WHERE id=?',(pw_hash(x.new_password,salt),salt,row['user_id']))
        c.execute('DELETE FROM reset_tokens WHERE user_id=?',(row['user_id'],))
        audit(c,'password_reset_completed',row['user_id'],{})
    return {'reset':True,'message':'Contraseña actualizada. Inicia sesión de nuevo.'}

@app.post('/admin/proposals')
def admin_create_proposal(x: ProposalInput, _=Depends(require_admin)):
    if x.ends <= x.starts or x.ends-x.starts > 30*24*3600:
        raise HTTPException(422,'La fecha de cierre debe ser posterior al inicio y el plazo no puede superar 30 días')
    pid=secrets.token_urlsafe(12); t=now()
    with db() as c:
        c.execute('INSERT INTO proposals(id,title,description,starts,ends,created) VALUES(?,?,?,?,?,?)',(pid,x.title.strip(),x.description.strip(),x.starts,x.ends,t))
        audit(c,'proposal_created',pid,{'starts':x.starts,'ends':x.ends})
    return {'id':pid,'title':x.title.strip(),'description':x.description.strip(),'starts':x.starts,'ends':x.ends}

@app.post('/admin/proposals/{proposal_id}/close')
def admin_close_proposal(proposal_id: str, _=Depends(require_admin)):
    t=now()
    with db() as c:
        p=c.execute('SELECT starts,ends FROM proposals WHERE id=?',(proposal_id,)).fetchone()
        if not p: raise HTTPException(404,'Propuesta no encontrada')
        if p['starts']>t: raise HTTPException(409,'No se puede cerrar una votación que aún no ha comenzado')
        if p['ends']<=t: return {'closed':True,'ends':p['ends'],'already_closed':True}
        c.execute('UPDATE proposals SET ends=? WHERE id=?',(t,proposal_id))
        audit(c,'proposal_closed_by_admin',proposal_id,{'ends':t})
    return {'closed':True,'ends':t,'already_closed':False}

@app.post('/votes')
def cast_vote(x:CastVote,u=Depends(auth)):
    if not u['email_verified']: raise HTTPException(403,'Correo sin verificar')
    if x.choice not in ('favor','contra','blanco'): raise HTTPException(422,'Opción de voto inválida')
    with db() as c:
        p=c.execute('SELECT * FROM proposals WHERE id=?',(x.proposal_id,)).fetchone()
        if not p: raise HTTPException(404,'Propuesta no encontrada')
        t=now()
        if t<p['starts']: raise HTTPException(409,'La votación aún no ha comenzado')
        if t>=p['ends']: raise HTTPException(409,'La votación está cerrada')
        try: c.execute('INSERT INTO votes(user_id,proposal_id,choice,created) VALUES(?,?,?,?)',(u['id'],x.proposal_id,x.choice,t))
        except sqlite3.IntegrityError: raise HTTPException(409,'Ya has votado en esta propuesta; no se puede cambiar el voto')
        audit(c,'vote_cast',u['id'],{'proposal_id':x.proposal_id})
    return {'accepted':True,'message':'Voto registrado por el servidor'}

@app.get('/votes/mine')
def my_votes(u=Depends(auth)):
    with db() as c: rows=c.execute('SELECT proposal_id,choice,created FROM votes WHERE user_id=? ORDER BY created DESC',(u['id'],)).fetchall()
    return [dict(r) for r in rows]

@app.get('/audit/verify')
def verify_audit():
    with db() as c: rows=c.execute('SELECT * FROM audit ORDER BY seq').fetchall()
    prev='0'*64
    for r in rows:
        body=json.dumps({'at':r['at'],'event':r['event'],'subject_hash':r['subject_hash'],'payload':json.loads(r['payload']),'prev_hash':prev},sort_keys=True,separators=(',',':'))
        digest=hashlib.sha256(body.encode()).hexdigest()
        if r['prev_hash']!=prev or r['entry_hash']!=digest: return {'valid':False,'checked':r['seq']}
        prev=digest
    return {'valid':True,'entries_checked':len(rows)}

@app.get('/results/{proposal_id}')
def results(proposal_id:str):
    with db() as c:
        p=c.execute('SELECT ends FROM proposals WHERE id=?',(proposal_id,)).fetchone()
        if not p: raise HTTPException(404,'Propuesta no encontrada')
        if now()<p['ends']: raise HTTPException(403,'Los resultados se publican al cerrar la votación')
        rows=c.execute('SELECT choice,COUNT(*) n FROM votes WHERE proposal_id=? GROUP BY choice',(proposal_id,)).fetchall()
    return {r['choice']:r['n'] for r in rows}
