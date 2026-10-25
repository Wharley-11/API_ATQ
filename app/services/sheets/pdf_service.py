import re
from typing import List, Tuple, Dict, Any, Optional
from PyPDF2 import PdfReader
from io import BytesIO
import logging

logger = logging.getLogger(__name__)

# Padrões regex
PADRAO_DATA = re.compile(r"\d{2}\s(?:Jan|Fev|Mar|Abr|Mai|Jun|Jul|Ago|Set|Out|Nov|Dez),\s\d{4}")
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
        calendar = []
        indice_data = []

        for inicio_pagina, fim_pagina in limites_pagina:
            cabecalho_idx = [
                i for i in range(inicio_pagina, fim_pagina)
                if dados[i].strip().startswith(CABECALHO_TABELA)
            ]
            datas_idx = [
                i for i in range(inicio_pagina, fim_pagina)
                if PADRAO_DATA.fullmatch(dados[i].strip())
            ]

            if len(cabecalho_idx) != len(datas_idx):
                logger.debug(f"Aviso: Divergência entre cabeçalhos ({len(cabecalho_idx)}) e datas ({len(datas_idx)}).")

            for pos, cab_idx in enumerate(cabecalho_idx):
                if pos < len(datas_idx):
                    data_str = dados[datas_idx[pos]].strip()
                    calendar.append(data_str)
                    indice_data.append(cab_idx)

                    fim_sessao = cabecalho_idx[pos+1] if pos + 1 < len(cabecalho_idx) else fim_pagina
                    for i in range(cab_idx, fim_sessao):
                        data_por_item[i] = data_str

        return data_por_item

    @staticmethod
    def _split_name_money(texto: str):
        for case in TIPOS_MOVIMENTO:
            parts = texto.split(case, 1)
            nome = parts[0].strip()
            valor_raw = parts[1][2:] if len(parts[1]) > 2 else "0"

            valor_str = re.sub(r"[^\d\.\-+]", "", valor_raw.replace(",", "."))

            try:
                valor = float(valor_str) if valor_str else 0.0
                return nome, valor
            except ValueError:
                logger.warning(f"Erro ao converter valor: {valor_str}")
                return nome, 0.0
        raise ValueError(f"Nenhum movimento detectado em {texto}")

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
        name, value_raw = dd_extrated.split(case, 1)
        value_str = re.sub(
            r"[^\d\.\-+]", "", value_raw[2:].replace(",", ".")
        )
        if not value_str:
            logger.warning(
                "Valor não encontrado para a movimentação '%s'; usando 0.0",
                case,
            )
            return (name, 0.0)

        return (name, float(value_str))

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

        for idx, check in enumerate(dd_extrated):
            item_date = date_por_item[idx] if (date_por_item and idx < len(date_por_item)) else ""

            if "Depósito de vendas" in check:
                _, valor = self.split_name_money(check, "Depósito de vendas")
                detalhe = check.split("Depósito de vendas", 1)[1]
                nome = re.sub(r"\s*[+-]\s*[\d.,]+\s*$", "", detalhe).strip()
                tipo = "Depósito de vendas"
            else:
                movement = next(
                    (
                        movement
                        for movement in TIPOS_MOVIMENTO
                        if movement in check
                    ),
                    None,
                )
                if movement is None:
                    continue
                nome_prefixo, valor = self.split_name_money(check, movement)
                tipo, nome = self._extract_type_and_name(nome_prefixo)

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
