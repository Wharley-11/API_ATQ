from __future__ import annotations

import asyncio
import logging
from typing import Any

from supabase import AsyncClient, acreate_client

from app.config import settings
from app.services.marketplace.payments import refund_mercadopago_order, refund_payment

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 5
REFUND_BATCH_SIZE = 10


def _scalar_result(data: Any, field: str) -> str:
    if isinstance(data, str):
        return data
    if isinstance(data, dict) and isinstance(data.get(field), str):
        return data[field]
    if (
        isinstance(data, list)
        and len(data) == 1
        and isinstance(data[0], dict)
        and isinstance(data[0].get(field), str)
    ):
        return data[0][field]
    raise TypeError(f"RPC did not return a {field} value.")


async def process_refund_batch(admin_db: AsyncClient) -> int:
    result = await admin_db.rpc(
        "claim_late_payment_refunds",
        {"p_limit": REFUND_BATCH_SIZE},
    ).execute()
    rows = result.data
    if rows is None:
        return 0
    if not isinstance(rows, list):
        raise TypeError("Refund claim RPC did not return a row list.")

    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("Refund claim RPC returned an invalid row.")
        payment_id = row.get("payment_id")
        if not isinstance(payment_id, str) or not payment_id:
            raise ValueError("Refund claim row has no payment ID.")
        order_id = row.get("order_id")
        if not isinstance(order_id, str) or not order_id:
            raise ValueError("Refund claim row has no order ID.")

        try:
            order_result = (
                await admin_db.table("orders")
                .select("mercadopago_order_id")
                .eq("id", order_id)
                .maybe_single()
                .execute()
            )
            order_data = getattr(order_result, "data", None)
            provider_order_id = (
                order_data.get("mercadopago_order_id")
                if isinstance(order_data, dict)
                else None
            )
            if provider_order_id:
                refund = await asyncio.to_thread(
                    refund_mercadopago_order, provider_order_id, payment_id
                )
            else:
                refund = await asyncio.to_thread(refund_payment, payment_id)
            await admin_db.rpc(
                "complete_late_payment_refund",
                {
                    "p_payment_id": payment_id,
                    "p_refund_id": str(refund["id"]),
                },
            ).execute()
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            error = type(exc).__name__
            if status_code is not None:
                error = f"{error} (status {status_code})"
            retry_result = await admin_db.rpc(
                "retry_late_payment_refund",
                {"p_payment_id": payment_id, "p_error": error},
            ).execute()
            retry_status = _scalar_result(retry_result.data, "retry_late_payment_refund")
            if retry_status == "manual_review":
                logger.error(
                    "Late payment refund requires manual review; payment_id=%s",
                    payment_id,
                )
            continue

    return len(rows)


async def run_refund_worker(admin_db: AsyncClient) -> None:
    while True:
        try:
            await process_refund_batch(admin_db)
        except Exception:
            logger.exception("Late payment refund worker batch failed.")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    admin_db = await acreate_client(settings.database_url, settings.supabase_secret_key)
    await run_refund_worker(admin_db)


if __name__ == "__main__":
    asyncio.run(main())
