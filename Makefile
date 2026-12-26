.PHONY: build start stop clean restart ensure-db

# Docker creates a directory at a missing bind-mount source, and SQLite cannot open
# one, so the database file must exist before the containers do.
ensure-db:
	touch backend/alphaview.db

build: ensure-db
	docker compose up --build --force-recreate --no-start

start: ensure-db
	docker compose up --watch 

stop:
	docker compose stop
clean:
	docker compose down

restart: clean build start
