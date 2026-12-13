"""Compute ground-truth answers for all 10 tasks against the local parquet file."""
from __future__ import annotations

import json
import pathlib

import duckdb

DATA = pathlib.Path(__file__).parents[2] / "data" / "yellow_2024_01.parquet"
ZONE_CSV = pathlib.Path(__file__).parents[2] / "data" / "taxi_zone_lookup.csv"
OUT = pathlib.Path(__file__).parents[2] / "data" / "ground_truth.json"


def compute(con: duckdb.DuckDBPyConnection) -> dict[str, object]:
    t = str(DATA)
    z = str(ZONE_CSV) if ZONE_CSV.exists() else None

    t01 = con.execute(
        f"SELECT ROUND(AVG(fare_amount), 4) FROM '{t}' WHERE trip_distance > 10"
    ).fetchone()[0]

    if z:
        t02 = con.execute(f"""
            SELECT z.Zone FROM '{t}' t
            LEFT JOIN '{z}' z ON t.PULocationID = z.LocationID
            WHERE tpep_pickup_datetime >= '2024-01-01' AND tpep_pickup_datetime < '2024-01-02'
            GROUP BY z.Zone ORDER BY COUNT(*) DESC LIMIT 1
        """).fetchone()[0]
    else:
        t02 = con.execute(f"""
            SELECT PULocationID FROM '{t}'
            WHERE tpep_pickup_datetime >= '2024-01-01' AND tpep_pickup_datetime < '2024-01-02'
            GROUP BY PULocationID ORDER BY COUNT(*) DESC LIMIT 1
        """).fetchone()[0]

    t03 = con.execute(
        f"SELECT ROUND(AVG(CASE WHEN payment_type = 2 THEN 1.0 ELSE 0.0 END), 6) FROM '{t}'"
    ).fetchone()[0]

    # airport trips: RatecodeID 2 (JFK) or 3 (EWR), or airport location IDs (1=EWR,132=JFK,138=LaGuardia)
    t04 = con.execute(f"""
        SELECT ROUND(MEDIAN(tip_amount), 4) FROM '{t}'
        WHERE RatecodeID IN (2, 3) OR PULocationID IN (1, 132, 138) OR DOLocationID IN (1, 132, 138)
    """).fetchone()[0]

    t05 = con.execute(f"""
        WITH p99 AS (SELECT QUANTILE_CONT(fare_amount, 0.99) AS v FROM '{t}')
        SELECT COUNT(*) FROM '{t}', p99 WHERE fare_amount > v
    """).fetchone()[0]

    t06 = con.execute(f"""
        SELECT HOUR(tpep_pickup_datetime) AS hr
        FROM '{t}'
        WHERE trip_distance > 0 AND DATEDIFF('minute', tpep_pickup_datetime, tpep_dropoff_datetime) > 0
        GROUP BY hr
        ORDER BY AVG(trip_distance / (DATEDIFF('minute', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0)) DESC
        LIMIT 1
    """).fetchone()[0]

    t07 = con.execute(
        f"SELECT ROUND(SUM(congestion_surcharge), 2) FROM '{t}'"
    ).fetchone()[0]

    t08 = con.execute(
        f"SELECT COUNT(*) FROM (SELECT VendorID FROM '{t}' GROUP BY VendorID HAVING COUNT(*) > 1000000)"
    ).fetchone()[0]

    if z:
        # JFK = LocationID 132; Midtown Manhattan zones (140,141,142,143,144,163,230,234,236,237,238,239,262,263)
        midtown = "(140,141,142,143,144,163,230,234,236,237,238,239,262,263)"
        t09 = con.execute(f"""
            SELECT ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_amount), 2)
            FROM '{t}'
            WHERE PULocationID = 132 AND DOLocationID IN {midtown}
        """).fetchone()[0]
    else:
        t09 = con.execute(f"""
            SELECT ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY total_amount), 2)
            FROM '{t}'
            WHERE PULocationID = 132
        """).fetchone()[0]

    t10 = con.execute(f"""
        SELECT
            ROUND(AVG(CASE WHEN DAYOFWEEK(tpep_pickup_datetime) BETWEEN 2 AND 6 THEN fare_amount END), 4) AS weekday,
            ROUND(AVG(CASE WHEN DAYOFWEEK(tpep_pickup_datetime) IN (1, 7) THEN fare_amount END), 4) AS weekend
        FROM '{t}'
    """).fetchone()

    return {
        "t01": t01,
        "t02": t02,
        "t03": t03,
        "t04": t04,
        "t05": t05,
        "t06": t06,
        "t07": t07,
        "t08": t08,
        "t09": t09,
        "t10": {"weekday": t10[0], "weekend": t10[1]},
    }


def main() -> None:
    if not DATA.exists():
        raise FileNotFoundError(f"Run `make data` first. Expected: {DATA}")
    con = duckdb.connect()
    results = compute(con)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))
    print(f"Ground truth written to {OUT}")
    print("\n".join(f"  {k}: {v}" for k, v in results.items()))


if __name__ == "__main__":
    main()
