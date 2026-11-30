import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException, status

from app.services.marketplace import payments


class TestMarketplacePayments(unittest.TestCase):
    def test_create_order_uses_official_endpoint_and_provider_idempotency_key(self):
        response_body = {"id": "ORD-123"}
        with patch.object(
            payments, "_orders_api_request", return_value=(201, response_body)
        ) as request:
            response = payments.create_mercadopago_order(
                {"type": "online"}, "checkout-local-order"
            )

        request.assert_called_once_with(
            "POST",
            "/v1/orders",
            idempotency_key="checkout-local-order",
            payload={"type": "online"},
        )
        self.assertEqual(response, response_body)

    def test_create_order_rejects_provider_validation_error(self):
        with patch.object(payments, "_orders_api_request", return_value=(400, {"error": "invalid"})):
            with self.assertRaises(HTTPException) as raised:
                payments.create_mercadopago_order({}, "checkout-local-order")
        self.assertEqual(raised.exception.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

    def test_order_refund_uses_provider_order_refund_endpoint(self):
        response_body = {"transactions": {"refunds": [{"id": "REF-123"}]}}
        with patch.object(
            payments, "_orders_api_request", return_value=(201, response_body)
        ) as request:
            response = payments.refund_mercadopago_order("ORD-123", "PAY-123")

        request.assert_called_once_with(
            "POST",
            "/v1/orders/ORD-123/refund",
            idempotency_key="late-payment-refund-PAY-123",
        )
        self.assertEqual(response, {"id": "REF-123"})

    def test_order_refunds_use_distinct_idempotency_keys_per_payment(self):
        response_body = {"transactions": {"refunds": [{"id": "REF-123"}]}}
        with patch.object(
            payments, "_orders_api_request", return_value=(201, response_body)
        ) as request:
            payments.refund_mercadopago_order("ORD-123", "PAY-123")
            payments.refund_mercadopago_order("ORD-123", "PAY-456")

        self.assertEqual(
            [
                call.kwargs["idempotency_key"]
                for call in request.call_args_list
            ],
            [
                "late-payment-refund-PAY-123",
                "late-payment-refund-PAY-456",
            ],
        )

    def test_webhook_signature_uses_lowercase_order_id_in_manifest(self):
        import hashlib
        import hmac

        secret = "webhook-secret"
        manifest = "id:ord01abc;request-id:req-123;ts:123456;"
        signature = hmac.new(
            secret.encode(), manifest.encode(), hashlib.sha256
        ).hexdigest()
        with patch.object(payments.settings, "mp_webhook_secret", secret):
            valid = payments.verify_webhook_signature(
                x_signature=f"ts=123456,v1={signature}",
                x_request_id="req-123",
                data_id="ORD01ABC",
            )
        self.assertTrue(valid)

    def test_refund_uses_provider_idempotency_key(self):
        refund_api = MagicMock()
        refund_api.create.return_value = {
            "status": 201,
            "response": {"id": "refund-123"},
        }
        sdk = MagicMock()
        sdk.refund.return_value = refund_api

        with patch.object(payments, "_sdk", sdk):
            response = payments.refund_payment("payment-123")

        request_options = refund_api.create.call_args.kwargs["request_options"]
        self.assertEqual(
            request_options.custom_headers["x-idempotency-key"],
            "late-payment-refund-payment-123",
        )
        self.assertEqual(response["id"], "refund-123")


if __name__ == "__main__":
    unittest.main()
