import unittest

from app.services.sheets.pdf_service import PDFService


class TestPDFService(unittest.TestCase):
    def setUp(self):
        self.service = PDFService()

    def test_split_name_money_raises_when_value_is_missing(self):
        with self.assertRaisesRegex(ValueError, "Valor monetário não encontrado"):
            self.service.split_name_money("Transferência Recebido", "Recebido")

    def test_split_name_money_parses_brazilian_amount(self):
        name, value = self.service.split_name_money(
            "Transferência Recebido + R$ 1.234,50", "Recebido"
        )

        self.assertEqual(name, "Transferência ")
        self.assertEqual(value, 1234.5)

    def test_process_statement_groups_fragmented_fields_and_dates(self):
        fragments = [
            "Data",
            "Hora",
            "Tipo de transação",
            "Nome",
            "Detalhe",
            "Valor (R$)",
            "22:09",
            "Pix",
            "Pix Davi Bianchini Stoll",
            "Enviado",
            "-32,89",
            "Saldo do dia",
            "+ 312,05",
            "Data",
            "Hora",
            "Tipo de transação",
            "Nome",
            "Detalhe",
            "Valor (R$)",
            "16:09",
            "Pix",
            "Pix Alice da Silva",
            "Recebido",
            "+10,00",
            "07 Ago,",
            "2026",
            "08 Ago,",
            "2026",
        ]
        dates = self.service.extract_calendar(fragments, [(0, len(fragments))])

        entries, expenses = self.service.process_statement_transactions(
            fragments, dates
        )

        self.assertEqual(
            entries,
            [
                {
                    "tipo": "Pix",
                    "nome": "Alice da Silva",
                    "valor": 10.0,
                    "data": "08 Ago, 2026",
                    "_source_index": 19,
                }
            ],
        )
        self.assertEqual(
            expenses,
            [
                {
                    "tipo": "Pix",
                    "nome": "Davi Bianchini Stoll",
                    "valor": -32.89,
                    "data": "07 Ago, 2026",
                    "_source_index": 6,
                }
            ],
        )

    def test_process_statement_parses_combined_rows_and_split_header(self):
        fragments = [
            "Data Hora Tipo de transação Nome Detalhe Valor (R$)",
            "16:02 Pix Pix Guilherme da Cruz Silva Enviado -100,98",
            "Saldo do dia + 1.018,01",
            "Data",
            "Hora",
            "Tipo de transação",
            "Nome",
            "Detalhe",
            "Valor (R$)",
            "16:09 Pix Pix Alice da Silva Recebido +10,00",
            "Saldo do dia + 1.028,01",
            "22 Fev, 2026",
            "03 Mar, 2026",
        ]
        dates = self.service.extract_calendar(fragments, [(0, len(fragments))])

        entries, expenses = self.service.process_statement_transactions(
            fragments, dates
        )

        self.assertEqual(entries[0]["nome"], "Alice da Silva")
        self.assertEqual(entries[0]["valor"], 10.0)
        self.assertEqual(entries[0]["data"], "03 Mar, 2026")
        self.assertEqual(expenses[0]["nome"], "Guilherme da Cruz Silva")
        self.assertEqual(expenses[0]["valor"], -100.98)
        self.assertEqual(expenses[0]["data"], "22 Fev, 2026")


if __name__ == "__main__":
    unittest.main()
