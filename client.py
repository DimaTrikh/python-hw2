"""Интерактивный клиент для запуска на хосте."""
import getpass
import json
import os
from pathlib import Path

import httpx


def show(response):
    """Показать ответ сервиса, включая ошибки."""
    response.raise_for_status()
    data = response.json()
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return data


def main():
    """Войти, запускать задачи, проверять статусы и скачивать результаты."""
    base = os.getenv('API_URL', 'http://localhost:8000')
    with httpx.Client(base_url=base, timeout=15) as client:
        try:
            response = client.post('/auth/login', json={
                'username': input('Логин: '),
                'password': getpass.getpass('Пароль: ')})
            response.raise_for_status()
            token = response.json()['access_token']
            client.headers['Authorization'] = 'Bearer ' + token
        except httpx.HTTPError as exc:
            print('Ошибка входа:', exc)
            return
        ids = []
        while True:
            print('\n1 — типы задач; 2 — запуск; 3 — статусы; '
                  '4 — результат и файл; 5 — история; 0 — выход')
            choice = input('> ').strip()
            try:
                if choice == '0':
                    break
                if choice == '1':
                    show(client.get('/tasks'))
                elif choice == '2':
                    name = input('Тип (busy/pi): ')
                    prompt = 'Параметры JSON (например {"seconds": 5}): '
                    params = json.loads(input(prompt))
                    row = show(client.post('/runs', json={
                        'task_type': name, 'parameters': params}))
                    ids.append(row['id'])
                elif choice == '3':
                    for run_id in ids:
                        show(client.get(f'/runs/{run_id}'))
                elif choice == '4':
                    print('Запомненные ID:', ids)
                    run_id = input('ID запуска: ').strip()
                    row = show(client.get(f'/runs/{run_id}/result'))
                    for url in row['files']:
                        response = client.get(url)
                        response.raise_for_status()
                        folder = Path('downloads') / row['run_id']
                        folder.mkdir(parents=True, exist_ok=True)
                        target = folder / 'result.json'
                        target.write_bytes(response.content)
                        print('Файл:', target.resolve())
                elif choice == '5':
                    show(client.get('/runs'))
            except httpx.HTTPStatusError as exc:
                print('Ошибка:', exc.response.status_code, exc.response.text)
            except (httpx.RequestError, ValueError, OSError) as exc:
                print('Ошибка:', exc)


if __name__ == '__main__':
    main()
