import os, importlib, time, sys
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def make_app(tmp_path, monkeypatch):
    monkeypatch.setenv('VC_DB', str(tmp_path / 'test.db'))
    monkeypatch.setenv('VC_DEV_MODE', '1')
    monkeypatch.setenv('VC_SECRET', 'test-secret-that-is-long-enough-for-tests-123456')
    import main
    importlib.reload(main)
    return main, TestClient(main.app)


def account(client):
    r = client.post('/auth/register', json={'email':'test@example.com','password':'correct-horse-battery-staple'})
    assert r.status_code == 200
    token = r.json()['dev_verification_token']
    assert client.post('/auth/verify', params={'token':token}).status_code == 200
    r = client.post('/auth/login', json={'email':'test@example.com','password':'correct-horse-battery-staple'})
    assert r.status_code == 200
    return r.json()['access_token']


def test_register_verify_login_and_auth(tmp_path, monkeypatch):
    _, c = make_app(tmp_path, monkeypatch)
    assert c.get('/health').json()['identity_verification'] == 'NOT_IMPLEMENTED'
    r = c.post('/auth/register', json={'email':'test@example.com','password':'correct-horse-battery-staple'})
    assert r.status_code == 200
    token = r.json()['dev_verification_token']
    assert c.post('/auth/login', json={'email':'test@example.com','password':'correct-horse-battery-staple'}).status_code == 403
    assert c.post('/auth/verify', params={'token':token}).status_code == 200
    assert c.post('/auth/verify', params={'token':token}).status_code == 400
    assert c.post('/auth/login', json={'email':'test@example.com','password':'correct-horse-battery-staple'}).status_code == 200
    assert c.get('/votes/mine').status_code == 401


def test_vote_once_and_results_hidden_until_close(tmp_path, monkeypatch):
    main, c = make_app(tmp_path, monkeypatch)
    token = account(c)
    now = int(time.time())
    with main.db() as db:
        db.execute('INSERT INTO proposals(id,title,description,starts,ends,created) VALUES(?,?,?,?,?,?)', ('p1','Proposal','Test',now-30,now+3600,now))
    h = {'Authorization':f'Bearer {token}'}
    assert c.get('/results/p1').status_code == 403
    assert c.post('/votes', headers=h, json={'proposal_id':'p1','choice':'favor'}).status_code == 200
    assert c.post('/votes', headers=h, json={'proposal_id':'p1','choice':'contra'}).status_code == 409
    with main.db() as db: db.execute('UPDATE proposals SET ends=? WHERE id=?',(int(time.time())-1,'p1'))
    assert c.get('/results/p1').json()['favor'] == 1
    assert c.get('/audit/verify').json()['valid'] is True


def test_vote_rejects_future_proposal_and_bad_choice(tmp_path, monkeypatch):
    main, c = make_app(tmp_path, monkeypatch)
    token = account(c)
    now = int(time.time())
    with main.db() as db:
        db.execute('INSERT INTO proposals(id,title,description,starts,ends,created) VALUES(?,?,?,?,?,?)', ('future','Future','Test',now+3600,now+7200,now))
    h = {'Authorization':f'Bearer {token}'}
    assert c.post('/votes', headers=h, json={'proposal_id':'future','choice':'favor'}).status_code == 409
    assert c.post('/votes', headers=h, json={'proposal_id':'future','choice':'maybe'}).status_code == 422


def test_duplicate_email_and_short_password_rejected(tmp_path, monkeypatch):
    _, c = make_app(tmp_path, monkeypatch)
    payload = {'email':'repeat@example.com','password':'correct-horse-battery-staple'}
    assert c.post('/auth/register', json=payload).status_code == 200
    assert c.post('/auth/register', json=payload).status_code == 409
    assert c.post('/auth/register', json={'email':'short@example.com','password':'short'}).status_code == 422


def test_expired_verification_token_rejected(tmp_path, monkeypatch):
    main, c = make_app(tmp_path, monkeypatch)
    r = c.post('/auth/register', json={'email':'expired@example.com','password':'correct-horse-battery-staple'})
    token = r.json()['dev_verification_token']
    with main.db() as db:
        db.execute('UPDATE verify_tokens SET expires=? WHERE token_hash=?', (int(time.time()) - 1, main.token_hash(token)))
    assert c.post('/auth/verify', params={'token':token}).status_code == 400


def test_closed_results_include_all_choices_and_audit_chain(tmp_path, monkeypatch):
    main, c = make_app(tmp_path, monkeypatch)
    token = account(c)
    now = int(time.time())
    with main.db() as db:
        db.execute('INSERT INTO proposals(id,title,description,starts,ends,created) VALUES(?,?,?,?,?,?)', ('closed','Closed','Test',now-120,now-1,now-120))
        user = db.execute('SELECT id FROM users WHERE email=?', ('test@example.com',)).fetchone()['id']
        db.execute('INSERT INTO votes(user_id,proposal_id,choice,created) VALUES(?,?,?,?)', (user,'closed','blanco',now-30))
    result = c.get('/results/closed')
    assert result.status_code == 200
    assert result.json() == {'blanco':1}
    assert c.get('/audit/verify').json()['valid'] is True


def test_password_reset_flow_invalidates_old_password(tmp_path, monkeypatch):
    _, c = make_app(tmp_path, monkeypatch)
    account(c)
    r = c.post('/auth/password-reset/request', json={'email':'test@example.com'})
    assert r.status_code == 200
    token = r.json()['dev_reset_token']
    assert token
    assert c.post('/auth/password-reset/complete', json={'token':token,'new_password':'new-correct-horse-battery'}).status_code == 200
    assert c.post('/auth/password-reset/complete', json={'token':token,'new_password':'another-correct-horse'}).status_code == 400
    assert c.post('/auth/login', json={'email':'test@example.com','password':'correct-horse-battery-staple'}).status_code == 401
    assert c.post('/auth/login', json={'email':'test@example.com','password':'new-correct-horse-battery'}).status_code == 200


def test_admin_can_create_and_close_proposal_only_with_key(tmp_path, monkeypatch):
    monkeypatch.setenv('VC_ADMIN_KEY','test-admin-key-long-random-enough')
    main, c = make_app(tmp_path, monkeypatch)
    now = int(time.time())
    body={'title':'Propuesta de prueba','description':'Descripción suficientemente larga para probar el endpoint.','starts':now-10,'ends':now+3600}
    assert c.post('/admin/proposals', json=body).status_code == 403
    r=c.post('/admin/proposals', headers={'X-Admin-Key':'test-admin-key-long-random-enough'}, json=body)
    assert r.status_code == 200
    pid=r.json()['id']
    assert c.get('/proposals').json()[0]['id'] == pid
    close=c.post(f'/admin/proposals/{pid}/close', headers={'X-Admin-Key':'test-admin-key-long-random-enough'})
    assert close.status_code == 200 and close.json()['closed'] is True
    assert c.get(f'/results/{pid}').status_code == 200


def test_admin_rejects_invalid_duration(tmp_path, monkeypatch):
    monkeypatch.setenv('VC_ADMIN_KEY','test-admin-key-long-random-enough')
    _, c=make_app(tmp_path, monkeypatch)
    now=int(time.time())
    body={'title':'Propuesta de prueba','description':'Descripción suficientemente larga para probar el endpoint.','starts':now,'ends':now+31*24*3600}
    r=c.post('/admin/proposals', headers={'X-Admin-Key':'test-admin-key-long-random-enough'}, json=body)
    assert r.status_code == 422
