# Define the compose file sequence for local development as a variable
COMPOSE_DEV = docker-compose -f docker-compose.yml -f docker-compose.dev.yml

# This tells Make that up, down, and test are tasks to execute, not literal physical files on your hard drive.
.PHONY: up down test

up: 
	$(COMPOSE_DEV) up -d --build

down: 
	$(COMPOSE_DEV) down

test:
	$(COMPOSE_DEV) run --rm agent-api uv run pytest tests -v
