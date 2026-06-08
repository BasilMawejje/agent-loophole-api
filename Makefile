make up: 
	docker-compose up -d --build

make down: 
	docker-compose down

make test:
	docker-compose run --rm agent-api uv run pytest tests -v
