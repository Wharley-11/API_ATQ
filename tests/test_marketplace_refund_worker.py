import unittest
from unittest.mock import patch

from app.services.marketplace import refund_worker


class _Query:
    def __init__(self, data):
        self.data = data

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def maybe_single(self):
        return self

    async def execute(self):
        return type("Result", (), {"data": self.data})()


class _AdminDB:
    def __init__(self, results, order_data=None):
        self.results = iter(results)
        self.calls = []
        self.order_data = order_data

    def rpc(self, name, params):
        self.calls.append((name, params))
        return _Query(next(self.results))

    def table(self, _name):
        return _Query(self.order_data)


class TestMarketplaceRefundWorker(unittest.IsolatedAsyncioTestCase):
    async def test_processes_refund_and_marks_intent_completed(self):
        admin_db = _AdminDB(
            [
                [{"payment_id": "payment-123", "order_id": "order-123", "attempt_count": 1}],
                None,
            ]
        )

        with patch.object(
            refund_worker,
            "refund_payment",
            return_value={"id": "refund-123"},
        ) as refund:
            processed = await refund_worker.process_refund_batch(admin_db)

        self.assertEqual(processed, 1)
        refund.assert_called_once_with("payment-123")
        self.assertEqual(
            admin_db.calls[1],
            (
                "complete_late_payment_refund",
                {"p_payment_id": "payment-123", "p_refund_id": "refund-123"},
            ),
        )

    async def test_failed_refund_is_scheduled_for_retry(self):
        admin_db = _AdminDB(
            [
                [{"payment_id": "payment-123", "order_id": "order-123", "attempt_count": 1}],
                {"retry_late_payment_refund": "pending"},
            ]
        )

        with patch.object(
            refund_worker,
            "refund_payment",
            side_effect=RuntimeError("provider unavailable"),
        ):
            processed = await refund_worker.process_refund_batch(admin_db)

        self.assertEqual(processed, 1)
        self.assertEqual(
            admin_db.calls[1],
            (
                "retry_late_payment_refund",
                {"p_payment_id": "payment-123", "p_error": "RuntimeError"},
            ),
        )

    async def test_final_failed_attempt_is_logged_for_manual_review(self):
        admin_db = _AdminDB(
            [
                [{"payment_id": "payment-123", "order_id": "order-123", "attempt_count": 10}],
                {"retry_late_payment_refund": "manual_review"},
            ]
        )

        with (
            patch.object(refund_worker, "refund_payment", side_effect=RuntimeError()),
            patch.object(refund_worker.logger, "error") as log_error,
        ):
            await refund_worker.process_refund_batch(admin_db)

        log_error.assert_called_once()

    async def test_refunds_provider_order_when_order_id_is_available(self):
        admin_db = _AdminDB(
            [
                [{"payment_id": "payment-123", "order_id": "order-123", "attempt_count": 1}],
                None,
            ],
            order_data={"mercadopago_order_id": "mp-order-123"},
        )

        with (
            patch.object(
                refund_worker,
                "refund_mercadopago_order",
                return_value={"id": "refund-123"},
            ) as refund_order,
            patch.object(refund_worker, "refund_payment") as refund_payment,
        ):
            processed = await refund_worker.process_refund_batch(admin_db)

        self.assertEqual(processed, 1)
        refund_order.assert_called_once_with("mp-order-123", "payment-123")
        refund_payment.assert_not_called()


if __name__ == "__main__":
    unittest.main()
