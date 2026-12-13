.PHONY: setup test data demo
setup:
	uv venv && uv pip install -e ".[dev,agent]"
test:
	uv run pytest -q
data:  # NYC TLC yellow taxi, Jan 2024 (public)
	mkdir -p data && curl -L -o data/yellow_2024_01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet
demo:
	uv run smuggling-score runs/sample.jsonl
