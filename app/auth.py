"""Проверка паролей и токенов."""
import hashlib
import hmac
import secrets
import time

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session as DBSession

from app.db import Token, User, get_db

TTL = 3600
bearer = HTTPBearer(auto_error=False)


def password_hash(password, salt=None):
    """Вычислить PBKDF2-хеш пароля с солью."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(),
                                 bytes.fromhex(salt), 200000).hex()
    return f'{salt}:{digest}'


def verify_password(password, encoded):
    """Сравнить вычисленный и сохраненный хеши."""
    return hmac.compare_digest(password_hash(password, encoded.split(':')[0]),
                               encoded)


def token_digest(token):
    """Хешировать токен перед хранением в базе."""
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: DBSession = Depends(get_db),
):
    """Проверить Bearer-токен и получить ID владельца."""
    token = None
    if credentials:
        token = db.get(Token, token_digest(credentials.credentials))
    if token is None or token.expires <= time.time():
        raise HTTPException(401, 'Недействительный или истекший токен',
                            headers={'WWW-Authenticate': 'Bearer'})
    return token.user_id
