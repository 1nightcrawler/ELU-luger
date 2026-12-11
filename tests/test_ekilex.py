import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from app import create_app
from scripts.ekilex import lookup_word, main


class EkilexLookupTestCase(unittest.TestCase):
    @patch("app.api.ekilex.lookup_word")
    def test_lookup_api_returns_three_definitions(self, mock_lookup_word):
        mock_lookup_word.return_value = [
            {
                "lemma": "minema",
                "definitions": ["seletus 1", "seletus 2", "seletus 3", "seletus 4"],
            }
        ]
        client = create_app("testing").test_client()

        with patch.dict(os.environ, {"EKILEX_API_KEY": "test-key"}):
            response = client.get("/api/word-lookup", query_string={"word": "läks"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "results": [
                    {
                        "lemma": "minema",
                        "definitions": ["seletus 1", "seletus 2", "seletus 3"],
                    }
                ]
            },
        )
        mock_lookup_word.assert_called_once_with("läks", "test-key")

    @patch("scripts.ekilex.lookup_word")
    @patch("scripts.ekilex.load_dotenv")
    def test_top_option_limits_definitions_but_keeps_lemma(
        self, mock_load_dotenv, mock_lookup_word
    ):
        mock_lookup_word.return_value = [
            {
                "lemma": "minema",
                "definitions": ["seletus 1", "seletus 2", "seletus 3", "seletus 4"],
            }
        ]
        output = io.StringIO()

        with (
            patch.dict(os.environ, {"EKILEX_API_KEY": "test-key"}),
            patch.object(sys, "argv", ["ekilex.py", "läks", "--top", "3"]),
            redirect_stdout(output),
        ):
            exit_code = main()

        self.assertEqual(exit_code, 0)
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "Algvorm: minema",
                "Seletus: seletus 1",
                "Seletus: seletus 2",
                "Seletus: seletus 3",
            ],
        )

    @patch("app.ekilex.urllib.request.urlopen")
    def test_lookup_returns_lemma_and_unique_definitions(self, mock_urlopen):
        responses = [
            [
                {"wordId": 7, "wordValue": "go", "lang": "eng"},
                {"wordId": 42, "lang": "est"},
                {"wordId": 42, "lang": "est"},
            ],
            {
                "word": {"wordValue": "minema"},
                "lexemes": [
                    {
                        "meaning": {
                            "definitions": [
                                {"value": "moving toward a place", "lang": "eng"},
                                {
                                    "value": "liikudes kuhugi suunduma",
                                    "lang": "est",
                                },
                                {
                                    "value": "liikudes kuhugi suunduma",
                                    "lang": "est",
                                },
                            ]
                        }
                    }
                ]
            },
        ]
        mock_urlopen.side_effect = [
            io.BytesIO(json.dumps(response).encode("utf-8"))
            for response in responses
        ]

        results = lookup_word("läks", "test-key")

        self.assertEqual(
            results,
            [
                {
                    "lemma": "minema",
                    "definitions": ["liikudes kuhugi suunduma"],
                }
            ],
        )
        self.assertEqual(mock_urlopen.call_count, 2)
        form_request = mock_urlopen.call_args_list[0].args[0]
        self.assertTrue(form_request.full_url.endswith("/form/search/l%C3%A4ks"))
        self.assertEqual(form_request.get_header("Ekilex-api-key"), "test-key")


if __name__ == "__main__":
    unittest.main()