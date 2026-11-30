import hashlib
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID

from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from pydantic import ValidationError

from app.schemas.marketplace import (
    CartItemOut,
    CartOut,
    CheckoutRequest,
    ShippingOption,
    ShippingQuoteResponse,
)
from app.services.marketplace import client as marketplace
from app.utils.security import AuthenticatedUser


class TestMarketplaceCheckout(unittest.IsolatedAsyncioTestCase):
    def _order_provider_response(self, **overrides):
        response = {
            "id": "ORD-123",
            "external_reference": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
            "total_amount": "30.00",
            "total_paid_amount": "30.00",
            "currency_id": "BRL",
            "status": "processed",
            "status_detail": "accredited",
            "transactions": {
                "payments": [
                    {
                        "id": "PAY-123",
                        "paid_amount": "30.00",
                        "status": "processed",
                        "status_detail": "accredited",
                    }
                ]
            },
        }
        response.update(overrides)
        return response

    def _order_admin_db(self):
        admin_db = MagicMock()
        admin_db.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data={
                        "id": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                        "total": "30.00",
                        "mercadopago_order_id": None,
                    }
                )
            )
        )
        admin_db.table.return_value.update.return_value.eq.return_value.is_.return_value.select.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data=[{"mercadopago_order_id": "ORD-123"}]
                )
            )
        )
        admin_db.rpc.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"action": "paid"}])
        )
        return admin_db

    async def test_only_pix_and_card_are_accepted_and_pix_expiry_matches_provider_minimum(self):
        pix_request = CheckoutRequest(
            destination_cep="01001-000",
            shipping_service="PAC",
            payment={"method": "pix"},
            payer={"email": "buyer@example.com", "first_name": "APRO"},
        )
        pix_order = marketplace._build_mercadopago_order(
            "local-order", Decimal("30.00"), pix_request
        )
        payment = pix_order["transactions"]["payments"][0]
        self.assertEqual(payment["expiration_time"], "PT30M")
        self.assertEqual(payment["payment_method"], {"id": "pix", "type": "bank_transfer"})

        card_request = CheckoutRequest(
            destination_cep="01001-000",
            shipping_service="PAC",
            payment={
                "method": "credit_card",
                "payment_method_id": "visa",
                "token": "token-from-test-sdk",
                "installments": 1,
            },
            payer={"email": "buyer@example.com"},
        )
        card_payment = marketplace._build_mercadopago_order(
            "local-order", Decimal("30.00"), card_request
        )["transactions"]["payments"][0]
        self.assertNotIn("expiration_time", card_payment)

        with self.assertRaises(ValidationError):
            CheckoutRequest(
                destination_cep="01001-000",
                shipping_service="PAC",
                payment={"method": "boleto"},
                payer={"email": "buyer@example.com"},
            )

    async def test_checkout_creates_idempotent_pix_order_and_returns_qr_data(self):
        user = AuthenticatedUser(
            id="buyer-123",
            email="buyer@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        cart = CartOut(
            items=[
                CartItemOut(
                    id=UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8"),
                    product_id=UUID("cfa8bdb8-356d-4632-9b26-2e88c36a7265"),
                    product_name="Produto teste",
                    unit_price=Decimal("20.00"),
                    quantity=1,
                    subtotal=Decimal("20.00"),
                )
            ],
            subtotal=Decimal("20.00"),
        )
        shipping_quote = ShippingQuoteResponse(
            destination_cep="01001000",
            options=[
                ShippingOption(
                    service_name="PAC",
                    carrier="Correios",
                    price=Decimal("10.00"),
                    delivery_days=4,
                )
            ],
        )

        db = MagicMock()
        admin_db = MagicMock()
        admin_db.rpc.return_value.execute = AsyncMock(return_value=SimpleNamespace(data=True))
        tables = {}

        def table_for(name):
            if name not in tables:
                tables[name] = MagicMock()
            return tables[name]

        db.table.side_effect = table_for
        admin_db.table.side_effect = table_for
        for table_name in (
            "checkout_attempts",
            "orders",
            "orders_items",
            "order_status_history",
            "cart",
        ):
            table_for(table_name)
        tables["checkout_attempts"].select.return_value.eq.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data=None))
        )
        tables["orders"].select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data={
                        "id": "local",
                        "total": "30.00",
                        "mercadopago_order_id": None,
                    }
                )
            )
        )
        for table_name in ("orders", "orders_items", "order_status_history", "checkout_attempts"):
            tables[table_name].insert.return_value.execute = AsyncMock(
                return_value=SimpleNamespace(data=None)
            )
        attempt_update = tables["checkout_attempts"].update.return_value
        attempt_update.eq.return_value.eq.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )
        attempt_update.eq.return_value.eq.return_value.eq.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )
        tables["orders"].update.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )
        tables["orders"].update.return_value.eq.return_value.is_.return_value.select.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data=[{"mercadopago_order_id": "ORD-123"}]
                )
            )
        )
        tables["cart"].delete.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )

        def create_provider_order(payload, provider_idempotency_key):
            self.assertEqual(
                admin_db.rpc.call_args_list[-1].args[0],
                "claim_checkout_provider_attempt",
            )
            self.assertEqual(provider_idempotency_key, f"checkout-{payload['external_reference']}")
            self.assertEqual(payload["total_amount"], "30.00")
            return {
                "id": "ORD-123",
                "external_reference": payload["external_reference"],
                "total_amount": "30.00",
                "currency_id": "BRL",
                "status": "action_required",
                "status_detail": "waiting_transfer",
                "transactions": {
                    "payments": [
                        {
                            "id": "PAY-123",
                            "status": "action_required",
                            "payment_method": {
                                "id": "pix",
                                "type": "bank_transfer",
                                "qr_code": "pix-code",
                                "qr_code_base64": "base64-image",
                            },
                        }
                    ]
                },
            }

        with (
            patch(
                "app.services.marketplace.client.get_cart",
                new=AsyncMock(return_value=cart),
            ),
            patch(
                "app.services.marketplace.client.quote_cart_shipping",
                new=AsyncMock(return_value=shipping_quote),
            ),
            patch(
                "app.services.marketplace.client.create_mercadopago_order",
                side_effect=create_provider_order,
            ) as create_order,
        ):
            result = await marketplace.checkout(
                db,
                user,
                CheckoutRequest(
                    destination_cep="01001-000",
                    shipping_service="PAC",
                    payment={"method": "pix"},
                    payer={"email": "buyer@example.com"},
                ),
                "idempotency-123",
                admin_db,
            )

        order_id = tables["orders"].insert.call_args.args[0]["id"]
        admin_db.rpc.assert_any_call(
            "reserve_order_stock_atomic",
            {"p_order_id": order_id},
        )
        self.assertEqual(
            admin_db.rpc.call_args_list[1].args,
            (
                "claim_checkout_provider_attempt",
                {
                    "p_user_id": user.id,
                    "p_idempotency_key": "idempotency-123",
                    "p_order_id": order_id,
                },
            ),
        )
        create_order.assert_called_once()
        self.assertEqual(result.mercadopago_order_id, "ORD-123")
        self.assertEqual(result.payment_status, "action_required")
        self.assertEqual(result.qr_code, "pix-code")
        self.assertEqual(result.qr_code_base64, "base64-image")

    async def test_idempotent_retry_does_not_call_provider_without_claim(self):
        user = AuthenticatedUser(
            id="buyer-123",
            email="buyer@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        admin_db = MagicMock()
        admin_db.table.return_value.select.return_value.eq.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data={
                        "order_id": "order-123",
                        "request_fingerprint": None,
                        "status": "processing",
                        "response": None,
                        "provider_payload": {"external_reference": "order-123"},
                        "total": "30.00",
                    }
                )
            )
        )
        admin_db.rpc.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=False)
        )
        request = CheckoutRequest(
            destination_cep="01001-000",
            shipping_service="PAC",
            payment={"method": "pix"},
            payer={"email": "buyer@example.com"},
        )
        fingerprint = hashlib.sha256(
            request.model_dump_json().encode("utf-8")
        ).hexdigest()
        admin_db.table.return_value.select.return_value.eq.return_value.eq.return_value.maybe_single.return_value.execute.return_value.data[
            "request_fingerprint"
        ] = fingerprint

        with patch(
            "app.services.marketplace.client.create_mercadopago_order"
        ) as create_order:
            with self.assertRaises(HTTPException) as raised:
                await marketplace.checkout(
                    MagicMock(),
                    user,
                    request,
                    "idempotency-123",
                    admin_db,
                )

        self.assertEqual(raised.exception.status_code, status.HTTP_409_CONFLICT)
        admin_db.rpc.assert_called_once_with(
            "claim_checkout_provider_attempt",
            {
                "p_user_id": user.id,
                "p_idempotency_key": "idempotency-123",
                "p_order_id": "order-123",
            },
        )
        create_order.assert_not_called()

    async def test_stock_conflict_returns_409_and_cancels_unreserved_order(self):
        user = AuthenticatedUser(
            id="buyer-123",
            email="buyer@example.com",
            role=1,
            issued_at=datetime.now(timezone.utc),
        )
        cart = CartOut(
            items=[
                CartItemOut(
                    id=UUID("cc896f27-235d-40f4-b96c-a36f86e7a1d8"),
                    product_id=UUID("cfa8bdb8-356d-4632-9b26-2e88c36a7265"),
                    product_name="Produto teste",
                    unit_price=Decimal("20.00"),
                    quantity=1,
                    subtotal=Decimal("20.00"),
                )
            ],
            subtotal=Decimal("20.00"),
        )
        shipping_quote = ShippingQuoteResponse(
            destination_cep="01001000",
            options=[
                ShippingOption(
                    service_name="PAC",
                    carrier="Correios",
                    price=Decimal("10.00"),
                    delivery_days=4,
                )
            ],
        )
        db = MagicMock()
        admin_db = MagicMock()
        rpc_call = MagicMock()
        rpc_call.execute = AsyncMock(
            side_effect=[
                APIError({"code": "P0001", "message": "insufficient_stock"}),
                SimpleNamespace(data=None),
            ]
        )
        admin_db.rpc.return_value = rpc_call
        tables = {}

        def table_for(name):
            if name not in tables:
                tables[name] = MagicMock()
            return tables[name]

        db.table.side_effect = table_for
        admin_db.table.side_effect = table_for
        for table_name in (
            "checkout_attempts",
            "orders",
            "orders_items",
            "order_status_history",
        ):
            table_for(table_name)
        tables["checkout_attempts"].select.return_value.eq.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(return_value=SimpleNamespace(data=None))
        )
        for table_name in ("orders", "orders_items", "order_status_history", "checkout_attempts"):
            tables[table_name].insert.return_value.execute = AsyncMock(
                return_value=SimpleNamespace(data=None)
            )
        attempt_update = tables["checkout_attempts"].update.return_value
        attempt_update.eq.return_value.eq.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )
        attempt_update.eq.return_value.eq.return_value.eq.return_value.eq.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=None)
        )

        with (
            patch(
                "app.services.marketplace.client.get_cart",
                new=AsyncMock(return_value=cart),
            ),
            patch(
                "app.services.marketplace.client.quote_cart_shipping",
                new=AsyncMock(return_value=shipping_quote),
            ),
            patch("app.services.marketplace.client.create_mercadopago_order") as create_order,
        ):
            with self.assertRaises(HTTPException) as raised:
                await marketplace.checkout(
                    db,
                    user,
                    CheckoutRequest(
                        destination_cep="01001-000",
                        shipping_service="PAC",
                        payment={"method": "pix"},
                        payer={"email": "buyer@example.com"},
                    ),
                    "idempotency-123",
                    admin_db,
                )

        self.assertEqual(raised.exception.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            admin_db.rpc.call_args_list[-1].args,
            (
                "finalize_order_stock_atomic",
                {
                    "p_order_id": tables["orders"].insert.call_args.args[0]["id"],
                    "p_mp_status": "cancelled",
                    "p_payment_id": None,
                },
            ),
        )
        create_order.assert_not_called()

    async def test_payment_webhook_uses_atomic_order_finalization_rpc(self):
        admin_db = MagicMock()
        admin_db.rpc.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"action": "paid"}])
        )

        await marketplace.process_payment_webhook(
            admin_db,
            "order-123",
            "approved",
            "payment-123",
        )

        admin_db.rpc.assert_called_once_with(
            "finalize_order_stock_atomic",
            {
                "p_order_id": "order-123",
                "p_mp_status": "approved",
                "p_payment_id": "payment-123",
            },
        )

    async def test_cancelled_payment_releases_reservation_atomically(self):
        admin_db = MagicMock()
        admin_db.rpc.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"action": "cancelled"}])
        )

        await marketplace.process_payment_webhook(
            admin_db,
            "order-123",
            "cancelled",
            "payment-123",
        )

        admin_db.rpc.assert_called_once_with(
            "finalize_order_stock_atomic",
            {
                "p_order_id": "order-123",
                "p_mp_status": "cancelled",
                "p_payment_id": "payment-123",
            },
        )

    async def test_late_approval_is_persisted_without_calling_provider_in_webhook(self):
        admin_db = MagicMock()
        admin_db.rpc.return_value.execute = AsyncMock(
            return_value=SimpleNamespace(data=[{"action": "refund_queued"}])
        )

        await marketplace.process_payment_webhook(
            admin_db,
            "order-123",
            "approved",
            "payment-123",
        )

        admin_db.rpc.assert_called_once_with(
            "finalize_order_stock_atomic",
            {
                "p_order_id": "order-123",
                "p_mp_status": "approved",
                "p_payment_id": "payment-123",
            },
        )

    async def test_rejected_payment_attempt_keeps_reservation_for_retry(self):
        admin_db = MagicMock()

        await marketplace.process_payment_webhook(
            admin_db,
            "order-123",
            "rejected",
            "payment-123",
        )

        admin_db.rpc.assert_not_called()

    async def test_approved_order_requires_matching_amount_currency_and_payment_identity(self):
        admin_db = self._order_admin_db()

        await marketplace.process_mercadopago_order(
            admin_db,
            self._order_provider_response(),
        )

        admin_db.rpc.assert_called_once_with(
            "finalize_order_stock_atomic",
            {
                "p_order_id": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                "p_mp_status": "approved",
                "p_payment_id": "PAY-123",
            },
        )

    async def test_approved_order_with_amount_mismatch_never_reaches_finalizer(self):
        admin_db = self._order_admin_db()

        with self.assertRaises(HTTPException) as raised:
            await marketplace.process_mercadopago_order(
                admin_db,
                self._order_provider_response(total_amount="29.99"),
            )

        self.assertEqual(raised.exception.status_code, status.HTTP_502_BAD_GATEWAY)
        admin_db.rpc.assert_not_called()
        admin_db.table.return_value.update.assert_not_called()

    async def test_partial_provider_payment_never_reaches_finalizer(self):
        admin_db = self._order_admin_db()

        with self.assertRaises(HTTPException) as raised:
            await marketplace.process_mercadopago_order(
                admin_db,
                self._order_provider_response(total_paid_amount="29.99"),
            )

        self.assertEqual(raised.exception.status_code, status.HTTP_502_BAD_GATEWAY)
        admin_db.rpc.assert_not_called()
        admin_db.table.return_value.update.assert_not_called()

    async def test_approved_order_without_payment_id_never_reaches_finalizer(self):
        admin_db = self._order_admin_db()
        provider_order = self._order_provider_response(
            transactions={"payments": [{"status": "processed", "status_detail": "accredited"}]}
        )

        with self.assertRaises(HTTPException) as raised:
            await marketplace.process_mercadopago_order(admin_db, provider_order)

        self.assertEqual(raised.exception.status_code, status.HTTP_502_BAD_GATEWAY)
        admin_db.rpc.assert_not_called()
        admin_db.table.return_value.update.assert_not_called()

    async def test_payment_notification_checks_amount_before_finalization(self):
        admin_db = self._order_admin_db()
        admin_db.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data={
                        "id": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                        "total": "30.00",
                    }
                )
            )
        )

        with self.assertRaises(HTTPException) as raised:
            await marketplace.process_mercadopago_payment(
                admin_db,
                {
                    "id": "PAY-123",
                    "external_reference": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                    "status": "approved",
                    "transaction_amount": "30.00",
                    "currency_id": "USD",
                },
            )

        self.assertEqual(raised.exception.status_code, status.HTTP_502_BAD_GATEWAY)
        admin_db.rpc.assert_not_called()

    async def test_verified_payment_notification_reaches_finalizer_with_provider_id(self):
        admin_db = self._order_admin_db()
        admin_db.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute = (
            AsyncMock(
                return_value=SimpleNamespace(
                    data={
                        "id": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                        "total": "30.00",
                    }
                )
            )
        )

        await marketplace.process_mercadopago_payment(
            admin_db,
            {
                "id": "PAY-123",
                "external_reference": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                "status": "approved",
                "transaction_amount": "30.00",
                "currency_id": "BRL",
            },
        )

        admin_db.rpc.assert_called_once_with(
            "finalize_order_stock_atomic",
            {
                "p_order_id": "c1fd6247-063f-4f66-87e0-8dce11b527fc",
                "p_mp_status": "approved",
                "p_payment_id": "PAY-123",
            },
        )


if __name__ == "__main__":
    unittest.main()
