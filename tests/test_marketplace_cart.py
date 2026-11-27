import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

from fastapi import HTTPException, status
from postgrest.exceptions import APIError

from app.services.marketplace.client import add_to_cart


class TestAddToCartErrors(unittest.IsolatedAsyncioTestCase):
    async def _invoke_with_rpc_error(self, code: str, message: str) -> HTTPException:
        db = MagicMock()
        rpc_call = MagicMock()
        rpc_call.execute = AsyncMock(side_effect=APIError({"code": code, "message": message}))
        db.rpc.return_value = rpc_call

        with self.assertRaises(HTTPException) as raised:
            await add_to_cart(
                db,
                "user-123",
                UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8"),
                5,
            )
        return raised.exception

    async def test_missing_rpc_is_not_reported_as_insufficient_stock(self):
        error = await self._invoke_with_rpc_error("PGRST202", "Function not found")

        self.assertEqual(error.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn("não está instalada", error.detail)

    async def test_actual_stock_error_returns_conflict(self):
        error = await self._invoke_with_rpc_error("P0001", "insufficient_stock")

        self.assertEqual(error.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(error.detail, "Estoque insuficiente.")


if __name__ == "__main__":
    unittest.main()
