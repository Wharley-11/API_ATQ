import unittest
from pathlib import Path


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "checkout_stock_reservation_join_fix.sql"
)
README_PATH = Path(__file__).resolve().parents[1] / "README.md"


class TestCheckoutIntegrityMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = MIGRATION_PATH.read_text(encoding="utf-8")

    def test_payment_identity_and_replays_are_persisted_idempotently(self):
        self.assertIn(
            "ADD COLUMN IF NOT EXISTS mercadopago_payment_id text",
            self.migration,
        )
        self.assertIn(
            "orders_mercadopago_payment_id_uidx",
            self.migration,
        )
        self.assertIn(
            "v_order_status IN ('paid', 'processing', 'shipped', 'delivered', 'returned')",
            self.migration,
        )
        self.assertIn("mercadopago_payment_id = v_payment_id", self.migration)
        self.assertIn(
            "queue_late_payment_refund(p_order_id, v_payment_id)",
            self.migration,
        )

    def test_reservations_are_locked_before_expiry_is_checked(self):
        lock_position = self.migration.index(
            "FROM public.order_stock_reservations AS reservations\n"
            "     WHERE reservations.order_id = p_order_id\n"
            "     ORDER BY reservations.product_id\n"
            "     FOR UPDATE"
        )
        clock_position = self.migration.index(
            "v_current_time := clock_timestamp();"
        )
        expiry_position = self.migration.index(
            "reservations.expires_at <= v_current_time"
        )
        self.assertLess(lock_position, clock_position)
        self.assertLess(clock_position, expiry_position)

    def test_only_legacy_stock_failures_are_converted_to_refunds(self):
        self.assertIn("WHEN SQLSTATE 'PZ001' THEN", self.migration)
        self.assertNotIn("WHEN SQLSTATE 'P0001' THEN", self.migration)

    def test_grants_are_restricted_without_adding_rls_policies(self):
        self.assertIn(
            "REVOKE ALL ON TABLE public.orders, public.orders_items, public.order_status_history",
            self.migration,
        )
        self.assertIn(
            "REVOKE SELECT (mercadopago_order_id, mercadopago_payment_id, payment_preference_id)",
            self.migration,
        )
        grant_start = self.migration.index("GRANT SELECT (\n")
        grant_end = self.migration.index(
            ") ON TABLE public.orders TO authenticated;",
            grant_start,
        )
        order_columns = self.migration[grant_start:grant_end]
        for private_column in (
            "mercadopago_order_id",
            "mercadopago_payment_id",
            "payment_preference_id",
        ):
            self.assertNotIn(private_column, order_columns)
        self.assertIn(
            ") ON TABLE public.orders TO authenticated;",
            self.migration,
        )
        self.assertNotIn(
            "GRANT SELECT ON TABLE public.orders,",
            self.migration,
        )
        self.assertIn(
            "The trusted backend must validate the provider resource",
            self.migration,
        )
        self.assertIn(
            "REVOKE TRUNCATE, REFERENCES, TRIGGER ON TABLE public.product",
            self.migration,
        )
        self.assertNotIn("CREATE POLICY", self.migration.upper())

    def test_order_updated_at_uses_wall_clock_after_lock_waits(self):
        self.assertIn("NEW.updated_at := clock_timestamp();", self.migration)
        self.assertIn("EXECUTE FUNCTION public.set_orders_updated_at()", self.migration)

    def test_migration_prerequisites_match_the_documented_application_order(self):
        readme = README_PATH.read_text(encoding="utf-8")
        orders_migration = (
            MIGRATION_PATH.parent / "mercadopago_orders_checkout.sql"
        ).read_text(encoding="utf-8")

        self.assertIn(
            "-- Apply after checkout_stock_reservations.sql "
            "and mercadopago_orders_checkout.sql.",
            self.migration,
        )
        self.assertIn(
            "ADD COLUMN IF NOT EXISTS mercadopago_order_id text",
            orders_migration,
        )
        order_migration_position = readme.index(
            "db/mercadopago_orders_checkout.sql"
        )
        finalization_migration_position = readme.index(
            "db/checkout_stock_reservation_join_fix.sql"
        )
        provider_claim_position = readme.index(
            "db/checkout_provider_attempt_claim.sql"
        )
        self.assertLess(order_migration_position, finalization_migration_position)
        self.assertLess(finalization_migration_position, provider_claim_position)


if __name__ == "__main__":
    unittest.main()
