import sqlite3
import unittest
from contextlib import closing
from pathlib import Path


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "checkout_stock_reservation_join_fix.sql"
)


class TestCheckoutStockReservationMigration(unittest.TestCase):
    def test_migration_filters_reservations_before_full_join(self):
        migration = MIGRATION_PATH.read_text(encoding="utf-8")
        self.assertIn(
            """FULL OUTER JOIN (
                    SELECT reservations.product_id, reservations.quantity
                      FROM public.order_stock_reservations AS reservations
                     WHERE reservations.order_id = p_order_id
                       AND reservations.status = 'reserved'
                  ) AS reservations
                    ON reservations.product_id = items.product_id""",
            migration,
        )

    def test_other_orders_reservations_do_not_create_a_mismatch(self):
        if sqlite3.sqlite_version_info < (3, 39, 0):
            self.skipTest("SQLite FULL OUTER JOIN requires version 3.39 or newer.")

        with closing(sqlite3.connect(":memory:")) as connection:
            result = connection.execute(
                """
            WITH order_items(product_id, quantity) AS (
                VALUES ('product-a', 2)
            ),
            all_reservations(order_id, product_id, quantity, status) AS (
                VALUES
                    ('current-order', 'product-a', 2, 'reserved'),
                    ('unrelated-order', 'product-b', 1, 'reserved')
            ),
            current_reservations AS (
                SELECT product_id, quantity
                  FROM all_reservations
                 WHERE order_id = 'current-order'
                   AND status = 'reserved'
            )
            SELECT EXISTS (
                SELECT 1
                  FROM order_items
                  FULL OUTER JOIN current_reservations USING (product_id)
                 WHERE order_items.product_id IS NULL
                    OR current_reservations.product_id IS NULL
                    OR order_items.quantity <> current_reservations.quantity
            )
                """
            ).fetchone()[0]

        self.assertEqual(result, 0)


if __name__ == "__main__":
    unittest.main()
