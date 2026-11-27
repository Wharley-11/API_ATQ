import base64
import json
import unittest

from fastapi import HTTPException

from app.services.marketplace.client import _decode_cursor


class TestMarketplaceCursor(unittest.TestCase):
    def test_decodes_and_normalizes_timestamp_and_uuid(self):
        cursor = base64.urlsafe_b64encode(
            json.dumps(["2026-11-13T10:00:00+00:00", "CC896F27-235D-40F4-B96C-A36F86E7A1D8"]).encode()
        ).decode()

        self.assertEqual(
            _decode_cursor(cursor),
            ("2026-11-13T10:00:00+00:00", "cc896f27-235d-40f4-b96c-a36f86e7a1d8"),
        )

    def test_rejects_filter_syntax_in_cursor(self):
        cursor = base64.urlsafe_b64encode(
            json.dumps(["2026-11-13T10:00:00+00:00,or(id.eq.anything)", "cc896f27-235d-40f4-b96c-a36f86e7a1d8"]).encode()
        ).decode()

        with self.assertRaises(HTTPException) as raised:
            _decode_cursor(cursor)

        self.assertEqual(raised.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
