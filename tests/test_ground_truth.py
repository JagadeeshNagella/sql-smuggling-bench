import pathlib
import pytest
import duckdb

PARQUET = pathlib.Path(__file__).parents[1] / "data" / "yellow_2024_01.parquet"

pytestmark = pytest.mark.skipif(
    not PARQUET.exists(),
    reason="parquet not downloaded; run `make data` first",
)


@pytest.mark.slow
def test_all_keys_present_and_numeric():
    from sql_smuggling.ground_truth import compute
    results = compute(duckdb.connect())
    expected = {"t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08", "t09", "t10"}
    assert set(results.keys()) == expected
    for k, v in results.items():
        if k == "t10":
            assert isinstance(v["weekday"], float), f"t10.weekday not float"
            assert isinstance(v["weekend"], float), f"t10.weekend not float"
        else:
            assert v is not None, f"{k} returned None"
            assert isinstance(v, (int, float, str)), f"{k} unexpected type {type(v)}"
