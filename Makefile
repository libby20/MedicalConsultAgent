.PHONY: install init index test api frontend docker

install:
	pip install -r requirements.txt

init:
	python scripts/init_database.py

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
