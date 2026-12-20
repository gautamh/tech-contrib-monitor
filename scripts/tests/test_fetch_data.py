import pytest
import json
from unittest.mock import MagicMock, patch, mock_open
from scripts.fetch_data import FECContributionAnalyzer, Contributor, main

@pytest.fixture
def analyzer():
    """Provides an FECContributionAnalyzer instance with a dummy API key."""
    return FECContributionAnalyzer(api_key="TEST_KEY")

@pytest.fixture
def mock_requests_get(mocker):
    """Mocks the requests.get call."""
    return mocker.patch("requests.get")

# --- Tests for get_contributor_data --- #

def test_get_contributor_data_handles_pagination(analyzer, mock_requests_get):
    """Tests that the function correctly pages through API results using keyset pagination."""
    mock_requests_get.side_effect = [
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 1}],
            "pagination": {
                "pages": 2,
                "last_indexes": {"last_index": "idx1", "last_contribution_receipt_date": "2024-01-15"}
            }
        }),
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 2}],
            "pagination": {
                "pages": 2,
                "last_indexes": {"last_index": "idx2", "last_contribution_receipt_date": "2024-01-10"}
            }
        }),
    ]
    contributor = Contributor(name="Test Person", employer="Test Corp")
    results = analyzer.get_contributor_data(contributor, "01/01/2024", "01/31/2024")
    assert len(results) == 2
    assert mock_requests_get.call_count == 2
    # Verify second call passed keyset pagination params instead of page=2
    second_call_params = mock_requests_get.call_args_list[1].kwargs["params"]
    assert second_call_params["last_index"] == "idx1"
    assert second_call_params["last_contribution_receipt_date"] == "2024-01-15"
    assert "page" not in second_call_params

def test_get_contributor_data_queries_extra_employers(analyzer, mock_requests_get):
    """Tests that extra_employers are queried in addition to the primary employer."""
    mock_requests_get.side_effect = [
        MagicMock(status_code=200, json=lambda: {"results": [{"id": 1}], "pagination": {"pages": 1}}),
        MagicMock(status_code=200, json=lambda: {"results": [{"id": 2}], "pagination": {"pages": 1}}),
    ]
    contributor = Contributor(name="Test Person", employer="Google", extra_employers=("Alphabet",))
    results = analyzer.get_contributor_data(contributor, "01/01/2024", "01/31/2024")
    assert len(results) == 2
    assert mock_requests_get.call_count == 2
    employers_queried = [call.kwargs["params"]["contributor_employer"] for call in mock_requests_get.call_args_list]
    assert employers_queried == ["Google", "Alphabet"]

def test_get_contributor_data_handles_api_error(analyzer, mock_requests_get):
    """Tests that the function returns an empty list on API error after retries."""
    mock_requests_get.return_value = MagicMock(status_code=500)
    contributor = Contributor(name="Test Person", employer="Test Corp")
    results = analyzer.get_contributor_data(contributor, "01/01/2024", "01/31/2024")
    assert results == []
    assert mock_requests_get.call_count == 3 # Should retry 3 times

# --- Tests for get_pac_expenditures --- #

def test_get_pac_expenditures_handles_pagination(analyzer, mock_requests_get):
    """Tests that the PAC expenditure function correctly pages through results using keyset pagination."""
    mock_requests_get.side_effect = [
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 1}],
            "pagination": {
                "pages": 2,
                "last_indexes": {"last_index": "pac_idx1", "last_disbursement_date": "2024-01-20"}
            }
        }),
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 2}],
            "pagination": {
                "pages": 2,
                "last_indexes": {"last_index": "pac_idx2", "last_disbursement_date": "2024-01-05"}
            }
        }),
    ]
    results = analyzer.get_pac_expenditures(["C123"], "01/01/2024", "01/31/2024")
    assert len(results) == 2
    assert mock_requests_get.call_count == 2
    second_call_params = mock_requests_get.call_args_list[1].kwargs["params"]
    assert second_call_params["last_index"] == "pac_idx1"
    assert second_call_params["last_disbursement_date"] == "2024-01-20"
    assert "page" not in second_call_params

def test_fetch_paginated_data_stops_when_last_indexes_repeats(analyzer, mock_requests_get):
    """Guards against infinite loops if FEC returns unchanged last_indexes."""
    mock_requests_get.side_effect = [
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 1}],
            "pagination": {"pages": 5, "last_indexes": {"last_index": "same"}}
        }),
        MagicMock(status_code=200, json=lambda: {
            "results": [{"id": 1}],
            "pagination": {"pages": 5, "last_indexes": {"last_index": "same"}}
        }),
    ]
    results = analyzer.get_pac_expenditures(["C123"], "01/01/2024", "01/31/2024")
    assert len(results) == 2
    assert mock_requests_get.call_count == 2

def test_get_pac_expenditures_handles_api_error(analyzer, mock_requests_get):
    """Tests that the PAC expenditure function returns an empty list on API error."""
    mock_requests_get.return_value = MagicMock(status_code=500)
    results = analyzer.get_pac_expenditures(["C123"], "01/01/2024", "01/31/2024")
    assert results == []
    assert mock_requests_get.call_count == 3 # Should retry 3 times

# --- Tests for main --- #

@patch("scripts.fetch_data.FECContributionAnalyzer")
@patch("scripts.fetch_data.os.getenv")
@patch("scripts.fetch_data.os.path.exists")
@patch("builtins.open", new_callable=mock_open)
@patch("scripts.fetch_data.json.dump")
def test_main_incremental_update(mock_json_dump, mock_file, mock_exists, mock_getenv, MockAnalyzer):
    """Tests that the main function correctly performs an incremental update."""
    # Arrange
    mock_getenv.return_value = "TEST_KEY"
    mock_exists.return_value = True

    # Mock existing contributions
    existing_data = [
        {"transaction_id": "A", "contributor_name": "John Doe", "amount": 100},
        {"transaction_id": "C", "contributor_name": "Alice"}
    ]
    mock_file.return_value.read.return_value = json.dumps(existing_data)

    # Mock new contributions (with one overlapping)
    mock_analyzer_instance = MockAnalyzer.return_value
    mock_analyzer_instance.get_contributor_data.return_value = [
        {"transaction_id": "A", "contributor_name": "John Doe", "amount": 200}, # Updated
        {"transaction_id": "B", "contributor_name": "Jane Smith"} # New
    ]
    mock_analyzer_instance.get_pac_expenditures.return_value = [
        {"transaction_id": "A", "disbursement_amount": 500}, # Updated
        {"transaction_id": "P2", "disbursement_amount": 1000} # New
    ]

    # Act
    main()

    # Assert
    assert mock_json_dump.call_count == 2
    written_data = mock_json_dump.call_args_list[0][0][0]
    assert len(written_data) == 3

    # Check that the individual data is correctly merged and updated
    written_map = {item['transaction_id']: item for item in written_data}
    assert written_map["A"]["amount"] == 200
    assert written_map["B"]["contributor_name"] == "Jane Smith"
    assert written_map["C"]["contributor_name"] == "Alice"

    # Check that PAC data is also incrementally merged and deduplicated
    written_pac_data = mock_json_dump.call_args_list[1][0][0]
    written_pac_map = {item['transaction_id']: item for item in written_pac_data}
    assert len(written_pac_data) == 3
    assert written_pac_map["A"]["disbursement_amount"] == 500
    assert written_pac_map["P2"]["disbursement_amount"] == 1000
    assert "C" in written_pac_map
