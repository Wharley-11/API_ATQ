import re
import unicodedata
from typing import List, Tuple, Dict, Any, Optional
from PyPDF2 import PdfReader
from io import BytesIO
import logging

logger = logging.getLogger(__name__)

# Padrões regex
PADRAO_DATA = re.compile(
    r"\d{1,2}\s+(?:Jan|Fev|Mar|Abr|Mai|Jun|Jul|Ago|Set|Out|Nov|Dez),\s+\d{4}",
    re.IGNORECASE,
)
PADRAO_HORA = re.compile(r"^\d{1,2}:\d{2}\b")
PADRAO_VALOR = re.compile(
    r"(?P<valor>[+-]?\s*(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{2}|\.\d{2}))\s*$"
)
CABECALHO_TABELA = "Data Hora Tipo de transação"

# Tipos de transação reconhecidos
TIPOS_TRANSACAO = ["Pix", "Débito", "Crédito"]
TIPOS_MOVIMENTO = ["Recebido", "Enviado", "Pagamento", "Devolvido", "Depósito de vendas"]

class PDFService:
    def extract_dados_from_file(self, file: bytes):
        try:
            reader = PdfReader(BytesIO(file))
            logger.info(f"PDF carregado: {len(reader.pages)} páginas")
            return (reader)
        except Exception as e:
            logger.error(f"Erro ao ler PDF: {str(e)}")
            raise

    def extract_dados(self, reader):
        dados = []
        limites_pagina = []

        for page_num, page in enumerate(reader.pages):
            inicio_pagina = len(dados)

            def extracted_text(texto, cm, tm, font_dict, font_size):
                if texto.strip():
                    dados.append(texto)

            page.extract_text(visitor_text=extracted_text)
            limites_pagina.append((inicio_pagina, len(dados)))
            logger.debug(f"Página {page_num + 1}:{len(dados) - inicio_pagina} elementos")

        logger.info(f"Total de elementos extraídos: {len(dados)}")
        return (dados, limites_pagina)

    def extract_calendar(self, dados: List[str], limites_pagina: List[Tuple[int, int]]):
        data_por_item: List[Optional[str]] = [None] * len(dados)

        for page_number, (inicio_pagina, fim_pagina) in enumerate(
            limites_pagina, start=1
        ):
            page_lines = self._page_lines(dados, inicio_pagina, fim_pagina)
            dates = self._page_dates(page_lines)
            day_groups = self._group_page_transactions(page_lines)

            if dates and len(dates) != len(day_groups):
                raise ValueError(
                    "Não foi possível associar as datas aos blocos de "
                    f"transações da página {page_number}"
                )

            for date, transactions in zip(dates, day_groups):
                for transaction in transactions:
                    for source_index in transaction["source_indices"]:
                        data_por_item[source_index] = date

        return data_por_item

    @staticmethod
    def _page_lines(
        dados: List[str], inicio: int, fim: int
    ) -> List[Tuple[int, str]]:
        lines = []
        for source_index in range(inicio, fim):
            for line in dados[source_index].splitlines():
                normalized_line = line.strip()
                if normalized_line:
                    lines.append((source_index, normalized_line))
        return lines

    @staticmethod
    def _normalize_header_text(text: str) -> str:
        decomposed = unicodedata.normalize("NFKD", text).casefold()
        return "".join(
            character
            for character in decomposed
            if not unicodedata.combining(character)
        )

    @classmethod
    def _is_header_fragment(cls, text: str) -> bool:
        normalized = cls._normalize_header_text(text).strip(" :()")
        combined_header_prefix = cls._normalize_header_text(CABECALHO_TABELA)
        if normalized in {
            "data",
            "hora",
            "tipo de transacao",
            "nome",
            "detalhe",
            "valor",
            "valor r$",
        }:
            return True

        if combined_header_prefix in normalized:
            return True

        return all(
            label in normalized
            for label in ("data", "hora", "transacao", "nome", "detalhe", "valor")
        )

    @classmethod
    def _page_dates(cls, page_lines: List[Tuple[int, str]]) -> List[str]:
        dates = []
        line_index = 0

        while line_index < len(page_lines):
            line = page_lines[line_index][1]
            if PADRAO_DATA.fullmatch(line):
                dates.append(line)
                line_index += 1
                continue

            for end_index in range(line_index + 1, min(line_index + 3, len(page_lines))):
                candidate = " ".join(
                    text for _, text in page_lines[line_index:end_index + 1]
                )
                if PADRAO_DATA.fullmatch(candidate):
                    dates.append(candidate)
                    line_index = end_index
                    break
            line_index += 1

        return dates

    @staticmethod
    def _amount_match(text: str):
        without_currency = re.sub(r"R\$\s*", "", text, flags=re.IGNORECASE)
        return PADRAO_VALOR.search(without_currency)

    @classmethod
    def _group_page_transactions(
        cls, page_lines: List[Tuple[int, str]]
    ) -> List[List[Dict[str, Any]]]:
        day_groups: List[List[Dict[str, Any]]] = []
        day_transactions: List[Dict[str, Any]] = []
        current_fragments: List[Tuple[int, str]] = []

        def finish_transaction():
            if not current_fragments:
                return
            day_transactions.append(
                {
                    "text": " ".join(text for _, text in current_fragments),
                    "source_index": current_fragments[0][0],
                    "source_indices": list(
                        dict.fromkeys(index for index, _ in current_fragments)
                    ),
                }
            )
            current_fragments.clear()

        def finish_day():
            if day_transactions:
                day_groups.append(list(day_transactions))
                day_transactions.clear()

        for source_index, line in page_lines:
            if PADRAO_DATA.fullmatch(line) or cls._is_header_fragment(line):
                continue

            if line.casefold().startswith("saldo do dia"):
                if current_fragments:
                    raise ValueError(
                        "Transação sem valor antes do saldo diário: "
                        + " ".join(text for _, text in current_fragments)
                    )
                finish_day()
                continue

            if PADRAO_HORA.match(line):
                if current_fragments:
                    raise ValueError(
                        "Transação sem valor antes da próxima transação: "
                        + " ".join(text for _, text in current_fragments)
                    )
                current_fragments.append((source_index, line))
            elif current_fragments:
                current_fragments.append((source_index, line))

            if current_fragments and cls._amount_match(line):
                finish_transaction()

        if current_fragments:
            raise ValueError(
                "Transação sem valor no fim da página: "
                + " ".join(text for _, text in current_fragments)
            )
        finish_day()
        return day_groups

    @classmethod
    def _group_transaction_fragments(
        cls, dados: List[str]
    ) -> List[Dict[str, Any]]:
        lines = cls._page_lines(dados, 0, len(dados))
        return [
            transaction
            for day_group in cls._group_page_transactions(lines)
            for transaction in day_group
        ]

    @classmethod
    def _extract_amount(cls, text: str) -> Tuple[float, str]:
        without_currency = re.sub(r"R\$\s*", "", text, flags=re.IGNORECASE)
        match = cls._amount_match(text)
        if match is None:
            raise ValueError(f"Valor monetário não encontrado em: {text}")

        value_text = re.sub(r"\s", "", match.group("valor"))
        if "," in value_text:
            value_text = value_text.replace(".", "").replace(",", ".")

        try:
            value = float(value_text)
        except ValueError as error:
            raise ValueError(f"Valor monetário inválido em: {text}") from error

        text_without_amount = without_currency[:match.start()].strip()
        return value, text_without_amount

    def split_pix(self, dados):
        dd_extrated = []
        for check in dados:
            if "Pix" in check:
                base_data = "Pix" + check.split("Pix", 1)[1]
                if base_data.startswith("Pix"):
                    dd_extrated.append(check.split("Pix", 1)[1])
            elif "Depósito de vendas" in check:
                base_data = "Depósito de vendas" + check.split("Depósito de vendas", 1)[1]
                if base_data.startswith("Depósito de vendas"):
                    dd_extrated.append(check.split("Depósito de vendas", 1)[1])
        return dd_extrated

    def anchor_dados(self, dados):
        dd_extrated = []
        for i, check in enumerate(dados):
            if check in ['Aprovada']:
                status = check
                value_liquid_raw = dados[i + 2]
                tipo = []
                for j in range(i - 1, max(-1, i - 10), -1):
                    if dados[j] in ['Pix', 'Débito', 'Crédito']:
                        tipo = dados[j]
                        break
                value_clean = value_liquid_raw.replace(' ', '').replace(',', '.')
                dd_extrated.append({
                    'tipo': tipo,
                    'status': status,
                    'valor': value_clean
                })
        return dd_extrated


    def split_name_money(self, dd_extrated, case):
        parts = re.split(re.escape(case), dd_extrated, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) != 2:
            raise ValueError(f"Movimento '{case}' não encontrado em: {dd_extrated}")

        value, _ = self._extract_amount(parts[1])
        return parts[0], value

    @staticmethod
    def _extract_type_and_name(name: str) -> Tuple[str, str]:
        name = re.sub(r"^\s*\d{2}:\d{2}\s*", "", name).strip()
        for transaction_type in TIPOS_TRANSACAO:
            pattern = re.compile(rf"^{re.escape(transaction_type)}\b", re.IGNORECASE)
            match = pattern.match(name)
            if match:
                name = name[match.end():].strip()
                duplicate_match = pattern.match(name)
                if duplicate_match:
                    name = name[duplicate_match.end():].strip()
                return transaction_type, name
        return "Desconhecido", name

    def infinite_date_processing(self, dd_extrated, date_por_item=None):
        dd_value_extrated_p = []
        dd_value_extrated_n = []
        data_p = []
        data_n = []

        for idx, check in enumerate(dd_extrated):
            item_date = date_por_item[idx] if (date_por_item and idx < len(date_por_item)) else ""
            valor_str = check['valor']
            if valor_str.startswith('+'):
                dd_value_extrated_p.append(valor_str)
                data_p.append(item_date)
            elif valor_str.startswith('-'):
                dd_value_extrated_n.append(valor_str)
                data_n.append(item_date)

        return (dd_value_extrated_p, dd_value_extrated_n, data_p, data_n)

    def date_processing(self, dd_extrated, date_por_item):
        data_p, data_n = [], []
        dd_name_extrated_p, dd_value_extrated_p = [], []
        dd_name_extrated_n, dd_value_extrated_n = [], []
        ind_name_p, ind_name_n = [], []
        ind_value_p, ind_value_n = [], []
        tipos_p, tipos_n = [], []

        for transaction in self._group_transaction_fragments(dd_extrated):
            idx = transaction["source_index"]
            check = transaction["text"]
            item_date = (
                date_por_item[idx]
                if date_por_item and idx < len(date_por_item)
                else ""
            )

            movement = next(
                (
                    movement
                    for movement in TIPOS_MOVIMENTO
                    if re.search(
                        re.escape(movement), check, flags=re.IGNORECASE
                    )
                ),
                None,
            )
            if movement is None:
                raise ValueError(
                    f"Movimento não reconhecido na transação: {check}"
                )

            nome_prefixo, valor = self.split_name_money(check, movement)
            if movement.casefold() == "depósito de vendas".casefold():
                movement_match = re.search(
                    re.escape(movement), check, flags=re.IGNORECASE
                )
                detalhe = check[movement_match.end():]
                _, nome = self._extract_amount(detalhe)
                tipo = "Depósito de vendas"
            else:
                tipo, nome = self._extract_type_and_name(nome_prefixo)

            if not nome:
                raise ValueError(f"Nome não encontrado na transação: {check}")

            if valor >= 0:
                dd_name_extrated_p.append(nome)
                dd_value_extrated_p.append(valor)
                data_p.append(item_date)
                ind_name_p.append(idx)
                ind_value_p.append(idx)
                tipos_p.append(tipo)
            else:
                dd_name_extrated_n.append(nome)
                dd_value_extrated_n.append(valor)
                data_n.append(item_date)
                ind_name_n.append(idx)
                ind_value_n.append(idx)
                tipos_n.append(tipo)


        return (
            data_p, data_n, 
            dd_name_extrated_p, dd_value_extrated_p, 
            dd_name_extrated_n, dd_value_extrated_n, 
            ind_name_p, ind_name_n, 
            ind_value_p, ind_value_n,
            tipos_p, tipos_n,
        )

    def process_statement_transactions(
        self, dados: List[str], date_por_item: List[Optional[str]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        (
            data_p,
            data_n,
            nomes_entrada,
            valores_entrada,
            nomes_saida,
            valores_saida,
            indices_entrada,
            indices_saida,
            _,
            _,
            tipos_entrada,
            tipos_saida,
        ) = self.date_processing(dados, date_por_item)

        def build_transactions(nomes, valores, datas, indices, tipos, sinal):
            if not (
                len(nomes)
                == len(valores)
                == len(datas)
                == len(indices)
                == len(tipos)
            ):
                raise ValueError("Dados extraídos de transações não estão alinhados")

            return [
                {
                    "tipo": tipo,
                    "nome": nome.strip(),
                    "valor": sinal * abs(float(valor)),
                    "data": data,
                    "_source_index": indice,
                }
                for nome, valor, data, indice, tipo in zip(
                    nomes, valores, datas, indices, tipos
                )
            ]

        entradas = build_transactions(
            nomes_entrada, valores_entrada, data_p, indices_entrada, tipos_entrada, 1
        )
        saidas = build_transactions(
            nomes_saida, valores_saida, data_n, indices_saida, tipos_saida, -1
        )
        return entradas, saidas

    def extract_transactions(
        self, file: bytes, pdf_type: int
    ) -> List[Dict[str, Any]]:
        if pdf_type != 1:
            raise ValueError(f"Tipo de PDF ainda não suportado: {pdf_type}")

        reader = self.extract_dados_from_file(file)
        dados, limites_pagina = self.extract_dados(reader)
        date_por_item = self.extract_calendar(dados, limites_pagina)
        entradas, saidas = self.process_statement_transactions(
            dados, date_por_item
        )
        transactions = entradas + saidas

        logger.info(f"{len(transactions)} transações extraídas do PDF")
        return transactions
