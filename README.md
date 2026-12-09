# Запуск ПкЗаЦенуОЗУ
1. Установи и открой Docker Desktop. Дождись его запуска.
2. Открой терминал в папке проекта, где находится `docker-compose.yml`.
3. Выполни команду:

```powershell
docker compose up -d --build
```

При первой сборке нужен интернет для загрузки Python и зависимостей. База данных и демонстрационные товары создаются автоматически.

4. Открой сайт: http://127.0.0.1:8000/

Активировать `.venv` и отдельно запускать Django не нужно. Если порт 8000 занят локальным сервером, останови его через Ctrl+C.

## Вход в админку

При первом запуске создай администратора:

```powershell
docker compose exec web python manage.py createsuperuser
```

Введи логин и пароль. Пароль при вводе не отображается.

Админка: http://127.0.0.1:8000/admin/

## Остановка

```powershell
docker compose down
docker compose stop
```

Данные сохраняются в файле `db.sqlite3` в папке проекта.

## Если команда docker не найдена

После установки Docker полностью перезапусти терминал и редактор. Если Docker установлен в папку пользователя Windows, можно выполнить:

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
docker compose up -d --build
```