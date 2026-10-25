import unittest

from app.services.sheets.pdf_service import PDFService


class TestPDFService(unittest.TestCase):
    def setUp(self):
        self.service = PDFService()

    def test_split_name_money_returns_zero_when_value_is_missing(self):
        name, value = self.service.split_name_money(
            "Transferência Recebido", "Recebido"
        )

        self.assertEqual(name, "Transferência ")
        self.assertEqual(value, 0.0)

    def test_split_name_money_parses_value(self):
        name, value = self.service.split_name_money(
            "Transferência Recebido + R$ 12,50", "Recebido"
        )

        self.assertEqual(name, "Transferência ")
        self.assertEqual(value, 12.5)


if __name__ == "__main__":
    unittest.main()
