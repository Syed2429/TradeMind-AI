run-backend:
	uvicorn backend.main:app --reload --port 8000

run-frontend:
	cd frontend && npm run dev

run-all:
	make run-backend & make run-frontend
