.PHONY: install migrate seed seed-replace index test api frontend docker

install:
	pip install -r requirements.txt

migrate:
	alembic upgrade head

seed:
	python scripts/seed_experts.py

seed-replace:
	python scripts/seed_experts.py --replace

index:
	python scripts/build_vector_index.py

test:
	pytest

api:
	python -m uvicorn app.main:app --reload

frontend:
	python -m streamlit run frontend/streamlit_app.py

docker:
	docker compose up --build
