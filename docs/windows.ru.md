# ZecBounty на Windows (симуляция)

Без WSL, Docker, Make и прав администратора. Платежи, PR и ответы AI в симуляции примерные.

Нужны Python 3.13 (`py -3.13`), Node.js 20.20+ или 22/24, Chrome для браузерного теста.

```powershell
cd $env:USERPROFILE\ZecBounty
py -3.13 scripts\win.py setup                 # один раз: пакеты, .env, PostgreSQL, миграции
.venv\Scripts\python scripts\win.py seed      # восемь примеров задач
.venv\Scripts\python scripts\win.py dev       # сайт: http://localhost:3010
```

В другом окне PowerShell:

| Команда | Что делает |
| --- | --- |
| `.venv\Scripts\python scripts\win.py stop` | Остановить сайт |
| `.venv\Scripts\python scripts\win.py stop-db` | Остановить PostgreSQL |
| `.venv\Scripts\python scripts\win.py check` | Тесты, линтер, типы, сборка |
| `.venv\Scripts\python scripts\win.py e2e` | Браузерный сценарий полного цикла (сайт должен работать) |
| `.venv\Scripts\python scripts\win.py doctor` | Состояние режима, миграций и обработчика |

PostgreSQL слушает только 127.0.0.1:55547, пароль сгенерирован и лежит в `.env`. Не публикуйте `.env`, `.pgdata` и `.pgsql`.

Для Testnet нужен Linux или WSL Ubuntu: zecd выпускается только под Linux. Скрипт кошельков для Linux — `scripts/zec_linux.py` (install, init, up, status, address, config, down).

## Демо-видео

При запущенном сайте (`win.py dev`) запишите сценарий с субтитрами, около 2,5 минуты, 1280×720:

```powershell
cd frontend
npx playwright install ffmpeg   # один раз
npx playwright test -c video.config.ts
```

Файл появится в `frontend\video-output\ZecBounty-demo.webm`. Сценарий лежит в `frontend\video\demo.spec.ts`, в каждом кадре есть пометка «Simulation · test coins».
