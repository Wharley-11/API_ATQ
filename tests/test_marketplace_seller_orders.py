import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

from app.services.marketplace import client as marketplace


class TestMarketplaceSellerOrders(unittest.IsolatedAsyncioTestCase):
    async def test_response_contains_only_seller_items_and_minimal_order_fields(self):
        order_id = UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8")
        product_id = UUID("cfa8bdb8-356d-4632-9b26-2e88c36a7265")
        admin_db = MagicMock()
        tables = {name: MagicMock() for name in ("product", "orders_items", "orders")}
        admin_db.table.side_effect = tables.__getitem__

        tables["product"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=MagicMock(data=[{"id": str(product_id)}])
        )
        tables["orders_items"].select.return_value.in_.return_value.execute = AsyncMock(
            return_value=MagicMock(
                data=[
                    {
                        "order_id": str(order_id),
                        "product_id": str(product_id),
                        "product_name": "Produto do vendedor",
                        "unit_price": "25.00",
                        "quantity": 2,
                    }
                ]
            )
        )
        (
            tables["orders"]
            .select.return_value.in_.return_value.in_.return_value.order.return_value.execute
        ) = AsyncMock(
            return_value=MagicMock(
                data=[
                    {
                        "id": str(order_id),
                        "status": "paid",
                        "tracking_code": None,
                        "created_at": "2026-11-25T14:00:00+00:00",
                    }
                ]
            )
        )

        result = await marketplace.list_seller_orders(
            admin_db,
            "d4f263b0-cf9d-4c48-bde1-065816f182c3",
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].items[0].product_name, "Produto do vendedor")
        self.assertEqual(
            set(result[0].model_dump()),
            {"id", "status", "tracking_code", "created_at", "items"},
        )
        tables["product"].select.return_value.eq.assert_called_once_with(
            "seller_id",
            "d4f263b0-cf9d-4c48-bde1-065816f182c3",
        )
        tables["orders_items"].select.return_value.in_.assert_called_once_with(
            "product_id",
            [str(product_id)],
        )


if __name__ == "__main__":
    unittest.main()
