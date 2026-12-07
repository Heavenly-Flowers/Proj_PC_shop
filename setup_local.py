from pathlib import Path
from secrets import token_urlsafe

path = Path(__file__).resolve().parent / '.secret_key'
if not path.exists():
    path.write_text(token_urlsafe(50), encoding='utf-8')
    print('Локальный секретный ключ создан.')
else:
    print('Локальный секретный ключ уже существует.')
