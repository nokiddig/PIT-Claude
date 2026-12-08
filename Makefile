COMPOSE = docker compose
WEB = $(COMPOSE) exec web

.PHONY: up down logs migrate migrations seed test lint check shell psql backup

up:            ## Build and start db, web, mailpit
	@test -f .env || cp .env.example .env
	$(COMPOSE) up -d --build

down:          ## Stop containers (data volumes are kept)
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f web

migrate:
	$(WEB) python manage.py migrate

migrations:    ## Generate migrations after changing models; review the files before keeping them
	# Run as the host user so the new files in ./backend are writable/owned by you.
	$(COMPOSE) exec --user "$(shell id -u):$(shell id -g)" web python manage.py makemigrations $(ARGS)

seed:          ## Load demo data (2 accounts per role); replaces previous demo data
	$(WEB) python manage.py seed_demo --force

test:
	$(WEB) python manage.py test --noinput --parallel 1 $(ARGS)

lint:
	$(WEB) ruff check /app/backend --config /app/pyproject.toml --no-cache

check:
	$(WEB) python manage.py check
	$(WEB) python manage.py makemigrations --check --dry-run

shell:
	$(WEB) python manage.py shell

psql:
	$(COMPOSE) exec db psql -U vulntrack vulntrack

backup:        ## Dump database + evidence into ./backups (see deploy/backup.sh)
	./deploy/backup.sh
