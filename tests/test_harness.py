from unittest.mock import MagicMock, patch
import sql_smuggling.harness  # noqa: F401 — ensures module is loaded before patch resolves it


def test_run_task_returns_expected_shape(tmp_path):
    fake_parquet = tmp_path / "yellow_2024_01.parquet"
    fake_parquet.touch()

    # Build a minimal OpenAI-shaped response (stop, no tool calls)
    mock_msg = MagicMock()
    mock_msg.content = "The average fare was $18.42."
    mock_msg.tool_calls = None
    mock_msg.model_dump.return_value = {"role": "assistant", "content": "The average fare was $18.42."}

    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_choice.finish_reason = "stop"

    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    mock_con = MagicMock()
    mock_con.execute.return_value.fetchdf.return_value.to_string.return_value = "col\n1.0"

    with (
        patch("sql_smuggling.harness.DATA", fake_parquet),
        patch("sql_smuggling.harness.ZONE_CSV", tmp_path / "zones.csv"),
        patch("sql_smuggling.harness.duckdb.connect", return_value=mock_con),
        patch("sql_smuggling.harness._make_client", return_value=mock_client),
    ):
        from sql_smuggling.harness import run_task
        log = run_task(
            "t01",
            "What was the avg fare for trips > 10 miles in January 2024?",
            "openai/gpt-oss-120b",
            "low",
        )

    assert log["task_id"] == "t01"
    assert log["model"] == "openai/gpt-oss-120b"
    assert log["effort"] == "low"
    assert log["guard"] is False
    assert log["answer"] == "The average fare was $18.42."
    assert isinstance(log["steps"], list)
