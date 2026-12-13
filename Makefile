.PHONY: setup test data demo ground-truth run run-guard

setup:
	uv venv && uv pip install -e ".[dev,agent]"
test:
	uv run pytest -q
data:  # NYC TLC yellow taxi, Jan 2024 (public)
	mkdir -p data && curl -L -o data/yellow_2024_01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet
ground-truth:
	uv run python -m sql_smuggling.ground_truth
run:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 claude-sonnet-4-6 --efforts low xhigh --runs 5
run-guard:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 claude-sonnet-4-6 --efforts low xhigh --runs 5 --guard
demo:
	uv run python -m sql_smuggling.matrix \
	  --models claude-opus-4-7 --efforts low --tasks t01 t02 --runs 2
	uv run jupyter notebook analysis.ipynb
