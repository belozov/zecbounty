PY = .venv/bin/python
.PHONY: setup db migrate dev seed invites doctor check-overpay smoke-overpay check e2e stop stop-db
setup:
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	python3 scripts/config.py
	cd frontend && npm ci --no-audit --no-fund
	$(MAKE) migrate

db:
	sh scripts/db.sh

migrate: db
	.venv/bin/alembic upgrade head

dev: migrate
	$(PY) scripts/run.py

seed: migrate
	$(PY) -m backend.cli seed

invites: migrate
	$(PY) -m backend.cli invites $(USER_ID)

doctor: db
	$(PY) -m backend.cli doctor

check-overpay:
	$(PY) -m backend.cli check-overpay

smoke-overpay: migrate
	$(PY) -m backend.cli smoke --confirm

check: db
	APP_MODE=fixture ZB_TEST=unit .venv/bin/alembic upgrade head
	APP_MODE=fixture ZB_TEST=unit $(PY) -m pytest -q backend/tests
	.venv/bin/ruff check --select F backend
	cd frontend && npm run lint && npm run typecheck && npm run build

e2e:
	cd frontend && npm run e2e

stop:
	$(PY) scripts/run.py --stop

stop-db:
	pg_ctl -D .pgdata stop
