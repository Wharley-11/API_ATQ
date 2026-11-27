import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

from fastapi import HTTPException

from app.schemas.marketplace import OrderStatusUpdateRequest
from app.services.marketplace import client as marketplace
from app.utils.security import AuthenticatedUser


class TestMarketplaceOrderStatus(unittest.IsolatedAsyncioTestCase):
    async def test_authorized_seller_writes_status_history_with_admin_client(self):
        order_id = UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8")
        product_id = UUID("cfa8bdb8-356d-4632-9b26-2e88c36a7265")
        seller_id = UUID("d4f263b0-cf9d-4c48-bde1-065816f182c3")
        actor = AuthenticatedUser(
            id=str(seller_id),
            email="seller@example.com",
            role=2,
            issued_at=datetime.now(timezone.utc),
        )

        admin_db = MagicMock()
        tables = {name: MagicMock() for name in ("orders", "product", "orders_items")}
        tables["order_status_history"] = MagicMock()
        admin_db.table.side_effect = tables.__getitem__
        tables["orders"].select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data={"id": str(order_id), "status": "paid"}))
        )
        tables["product"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"id": str(product_id)}])
        )
        tables["orders_items"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"product_id": str(product_id)}])
        )
        tables["orders"].update.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )
        (
            tables["orders"]
            .update.return_value.eq.return_value.eq.return_value.select.return_value.execute
        ) = AsyncMock(return_value=SimpleNamespace(data=[{"id": str(order_id)}]))

        event = {
            "status": "processing",
            "tracking_code": "TRACK-123",
            "note": "Enviado",
            "created_at": "2026-11-25T14:00:00+00:00",
            "changed_by": str(seller_id),
        }
        tables["order_status_history"].insert.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[event])
        )

        result = await marketplace.update_order_status(
            admin_db,
            actor,
            order_id,
            OrderStatusUpdateRequest(
                status="processing",
                tracking_code="TRACK-123",
                note="Enviado",
            ),
        )

        self.assertEqual(result.status, "processing")
        tables["order_status_history"].insert.assert_called_once_with(
            {
                "order_id": str(order_id),
                "status": "processing",
                "tracking_code": "TRACK-123",
                "note": "Enviado",
                "changed_by": str(seller_id),
            }
        )
        tables["orders"].update.assert_called_once_with({"status": "processing", "tracking_code": "TRACK-123"})

    async def test_unrelated_seller_cannot_write_status_history(self):
        order_id = UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8")
        actor = AuthenticatedUser(
            id="d4f263b0-cf9d-4c48-bde1-065816f182c3",
            email="seller@example.com",
            role=2,
            issued_at=datetime.now(timezone.utc),
        )

        admin_db = MagicMock()
        tables = {name: MagicMock() for name in ("orders", "product", "orders_items")}
        admin_db.table.side_effect = tables.__getitem__
        tables["orders"].select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data={"id": str(order_id), "status": "paid"}))
        )
        tables["product"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"id": "seller-product"}])
        )
        tables["orders_items"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"product_id": "other-product"}])
        )

        with self.assertRaises(HTTPException) as raised:
            await marketplace.update_order_status(
                admin_db,
                actor,
                order_id,
                OrderStatusUpdateRequest(status="shipped"),
            )

        self.assertEqual(raised.exception.status_code, 403)
        self.assertNotIn("order_status_history", tables)
        tables["orders"].update.assert_not_called()

    async def test_seller_cannot_mark_order_paid(self):
        order_id = UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8")
        actor = AuthenticatedUser(
            id="d4f263b0-cf9d-4c48-bde1-065816f182c3",
            email="seller@example.com",
            role=2,
            issued_at=datetime.now(timezone.utc),
        )
        admin_db = MagicMock()
        admin_db.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data={"id": str(order_id), "status": "processing"}))
        )

        with self.assertRaises(HTTPException) as raised:
            await marketplace.update_order_status(
                admin_db,
                actor,
                order_id,
                OrderStatusUpdateRequest(status="paid"),
            )

        self.assertEqual(raised.exception.status_code, 403)
        admin_db.table.return_value.update.assert_not_called()

    async def test_seller_cannot_skip_fulfillment_transition(self):
        order_id = UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8")
        actor = AuthenticatedUser(
            id="d4f263b0-cf9d-4c48-bde1-065816f182c3",
            email="seller@example.com",
            role=2,
            issued_at=datetime.now(timezone.utc),
        )
        admin_db = MagicMock()
        tables = {name: MagicMock() for name in ("orders", "product", "orders_items")}
        admin_db.table.side_effect = tables.__getitem__
        tables["orders"].select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data={"id": str(order_id), "status": "paid"}))
        )
        tables["product"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"id": "owned-product"}])
        )
        tables["orders_items"].select.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"product_id": "owned-product"}])
        )

        with self.assertRaises(HTTPException) as raised:
            await marketplace.update_order_status(
                admin_db,
                actor,
                order_id,
                OrderStatusUpdateRequest(status="shipped"),
            )

        self.assertEqual(raised.exception.status_code, 409)
        tables["orders"].update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
