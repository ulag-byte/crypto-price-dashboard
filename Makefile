.PHONY: up down ps logs restart ingest backfill

up:
	docker compose up -d

down:
	docker compose down

ps:
	docker compose ps

logs:
	docker compose logs -f

restart:
	docker compose down
	docker compose up -d

ingest:
	docker compose run --rm ingestion

backfill:
	docker compose run --rm ingestion sh -c "pip install -r requirements.txt && python backfill_binance_prices.py"