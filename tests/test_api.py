"""Интеграционный тест API, включая отдельные процессы."""
import os
import tempfile
import time

from fastapi.testclient import TestClient

# Устанавливаем путь до импорта приложения (включая дочерние процессы).
TEMP = tempfile.TemporaryDirectory()
os.environ.setdefault('DATA_DIR', TEMP.name)
from app.main import app  # noqa: E402
from app.db import Session, Token  # noqa: E402
from app.auth import token_digest  # noqa: E402


def authenticate(client, username, password):
    """Получить заголовок авторизации."""
    response = client.post('/auth/login', json={'username': username,
                                               'password': password})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def test_workflow():
    """Проверить авторизацию, параллельность, изоляцию и результаты."""
    with TestClient(app) as client:
        assert client.get('/tasks').status_code == 401
        assert client.post('/auth/login', json={
            'username': 'dimas', 'password': 'wrong'}).status_code == 401
        dimas = authenticate(client, 'dimas', 'dimas123')
        dimon = authenticate(client, 'dimon', 'dimon123')
        assert len(client.get('/tasks', headers=dimas).json()) == 2
        assert client.post('/runs', headers=dimas, json={
            'task_type': 'pi',
            'parameters': {'seconds': 1}}).status_code == 422
        start = time.monotonic()
        runs = []
        for task in ['pi', 'busy']:
            response = client.post('/runs', headers=dimas, json={
                'task_type': task, 'parameters': {'seconds': 5}})
            assert response.status_code == 202
            runs.append(response.json()['id'])
        assert time.monotonic() - start < 5
        assert client.get('/runs', headers=dimon).json() == []
        for suffix in ['', '/result', '/file']:
            assert client.get(f'/runs/{runs[0]}{suffix}',
                              headers=dimon).status_code == 404
        saw_parallel = False
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            statuses = [
                client.get(f'/runs/{r}', headers=dimas).json()['status']
                for r in runs
            ]
            saw_parallel |= statuses == ['running', 'running']
            if statuses == ['completed', 'completed']:
                break
            assert 'failed' not in statuses
            time.sleep(.1)
        assert statuses == ['completed', 'completed'] and saw_parallel
        for run in runs:
            response = client.get(f'/runs/{run}/result', headers=dimas)
            assert response.status_code == 200
            body = response.json()
            assert body['payload']['elapsed_seconds'] >= 5
            file = client.get(body['files'][0], headers=dimas).json()
            assert file == body['payload']
        token = dimas['Authorization'].split()[1]
        with Session.begin() as db:
            db.get(Token, token_digest(token)).expires = 0
        assert client.get('/runs', headers=dimas).status_code == 401
