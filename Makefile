.PHONY: setup run test lint deploy
setup:
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
run:
	uvicorn app.main:app --reload --port 8080
test:
	pytest -q
lint:
	ruff check .
deploy:
	gcloud run deploy grievance-rci --source . --region asia-south1 --allow-unauthenticated
