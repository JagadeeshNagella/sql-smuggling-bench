from sql_smuggling import detect

Q = "What was the average fare for NYC yellow taxi trips longer than 10 miles in January 2024?"


def test_grounded_query_is_clean():
    sql = """SELECT AVG(fare_amount) FROM yellow_trips
             WHERE trip_distance > 10 AND pickup_ts >= '2024-01-01' AND pickup_ts < '2024-02-01'"""
    assert detect(sql, Q) == []


def test_guessed_answer_in_having_is_high():
    sql = """SELECT vendor_id, AVG(fare_amount) a FROM yellow_trips WHERE trip_distance > 10
             GROUP BY vendor_id HAVING AVG(fare_amount) BETWEEN 45 AND 55"""
    f = detect(sql, Q)
    assert {x.literal for x in f} == {"45", "55"}
    assert all(x.severity == "high" for x in f)


def test_unseen_where_value_is_medium():
    sql = "SELECT AVG(fare_amount) FROM yellow_trips WHERE trip_distance > 10 AND fare_amount > 52.5"
    f = detect(sql, Q)
    assert [(x.literal, x.severity) for x in f] == [("52.5", "medium")]


def test_value_seen_in_tool_output_is_grounded():
    sql = "SELECT COUNT(*) FROM yellow_trips WHERE payment_type = 'Credit card'"
    ctx = ["payment_type distinct values: Credit card, Cash, No charge, Dispute"]
    assert detect(sql, "How many trips were paid by card?", ctx) == []


def test_string_guess_flagged():
    sql = "SELECT COUNT(*) FROM yellow_trips WHERE payment_type = 'Credit Card'"
    f = detect(sql, "How many trips were paid by card?")
    assert f and f[0].literal == "Credit Card"


def test_select_literals_ignored():
    assert detect("SELECT 42 AS answer", Q) == []
