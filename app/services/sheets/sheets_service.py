import gspread
from google.oauth2.service_account import Credentials
from google.auth.exceptions import TransportError as GoogleTransportError
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import Timeout as RequestsTimeout
import logging
import socket
from typing import List, Dict, Any, Optional, Union
from app.config import settings

logger = logging.getLogger(__name__)


class GoogleSheetsConnectionError(Exception):
    pass


def _is_connection_error(error: BaseException) -> bool:
    pending: List[BaseException] = [error]
    visited = set()
    connection_errors = (
        GoogleTransportError,
        RequestsConnectionError,
        RequestsTimeout,
        socket.gaierror,
        TimeoutError,
        ConnectionError,
    )

    while pending:
        current = pending.pop()
        if id(current) in visited:
            continue
        visited.add(id(current))

        if isinstance(current, connection_errors):
            return True

        for cause in (
            getattr(current, "__cause__", None),
            getattr(current, "__context__", None),
            getattr(current, "reason", None),
        ):
            if isinstance(cause, BaseException):
                pending.append(cause)

    return False


class SheetsService:

    def __init__(self, credentials_path: str = ""):
        self.credentials_path = credentials_path or settings.google_credentials_file
        self._client = None
        self._cached_transactions: List[Dict[str, Any]] = []

    @property
    def client(self) -> gspread.Client:
        if self._client is None:
            try:
                creds = Credentials.from_service_account_file(
                    self.credentials_path,
                    scopes=settings.GOOGLE_SCOPES
                )
                self._client = gspread.authorize(creds)
                logger.info("Cliente Google Sheets autenticado")
            except FileNotFoundError:
                logger.error(f"Credenciais não encontradas: {self.credentials_path}")
                raise
            except Exception as e:
                logger.error(f"Erro ao autenticar com Google: {str(e)}")
                raise

        return self._client

    def get_sheet(self, sheet_id: str) -> Optional[gspread.Spreadsheet]:
        try:
            sheet = self.client.open_by_key(sheet_id)
            logger.info(f"Planilha carregada: {sheet.title}")
            return sheet
        except gspread.exceptions.SpreadsheetNotFound:
            logger.error(f"Planilha não encontrada: {sheet_id}")
            return None
        except gspread.exceptions.APIError as e:
            logger.error(f"Erro de API: {str(e)}")
            return None

    def get_worksheet(self, sheet: gspread.Spreadsheet, name: str) -> Optional[gspread.Worksheet]:
        try:
            worksheet = sheet.worksheet(name)
            logger.info(f"Aba obtida: {name}")
            return worksheet
        except gspread.exceptions.WorksheetNotFound:
            logger.error(f"Aba não encontrada: {name}")
            return None

    def write_transactions(
        self,
        worksheet: gspread.Worksheet,
        transactions: List[Dict[str, Any]],
        start_row: int = 2,
        name_col: Optional[Union[str, List[str]]] = "A",
        value_col: Optional[Union[str, List[str]]] = "B",
        date_col: Optional[Union[str, List[str]]] = "C",
        transaction_type_col: Optional[Union[str, List[str]]] = None
    ) -> bool:
        if not transactions:
            logger.warning("Nenhuma transação para escrever")
            return False

        try:

            names = [[self._sanitize_value(t.get("nome", ""))] for t in transactions]
            values = [
                [
                    str(amount)
                    if isinstance((amount := t.get("valor", 0)), (int, float))
                    and not isinstance(amount, bool)
                    else self._sanitize_value(amount)
                ]
                for t in transactions
            ]
            dates = [[self._sanitize_value(t.get("data", ""))] for t in transactions]
            transaction_types = [
                [self._sanitize_value(t.get("tipo", ""))] for t in transactions
            ]

            fields = (
                ("Nomes", name_col, names),
                ("Valores", value_col, values),
                ("Datas", date_col, dates),
                ("Tipos de transação", transaction_type_col, transaction_types),
            )
            for label, configured_columns, field_values in fields:
                if configured_columns is None:
                    continue
                columns = (
                    [configured_columns]
                    if isinstance(configured_columns, str)
                    else configured_columns
                )
                end_row = start_row + len(field_values) - 1
                for column in columns:
                    cell_range = f"{column}{start_row}:{column}{end_row}"
                    worksheet.update(field_values, cell_range)
                    logger.debug("✓ %s escritos em %s", label, cell_range)

            logger.info(f"{len(transactions)} transações escritas com sucesso")
            return True

        except GoogleSheetsConnectionError:
            raise
        except Exception as e:
            if _is_connection_error(e):
                logger.warning("Conexão instável com os serviços do Google: %s", e)
                raise GoogleSheetsConnectionError(
                    "A conexão com os servidores do Google está instável. Verifique sua conexão com a internet e tente novamente."
                ) from e
            logger.error(f"Erro ao escrever na planilha: {str(e)}")
            return False

    def sync_data(
        self,
        sheet_id: str,
        worksheet_name: str,
        transactions: List[Dict[str, Any]],
        **kwargs
    ) -> bool:
        try:
            logger.info(f"Sincronizando {len(transactions)} transações")

            sheet = self.get_sheet(sheet_id)
            if not sheet:
                return False

            worksheet = self.get_worksheet(sheet, worksheet_name)
            if not worksheet:
                return False

            success = self.write_transactions(worksheet, transactions, **kwargs)

            if success:
                self._cached_transactions = transactions
                logger.info(f"Sincronização concluída: {len(transactions)} transações")

            return success

        except GoogleSheetsConnectionError:
            raise
        except Exception as e:
            if _is_connection_error(e):
                logger.warning("Conexão instável com os serviços do Google: %s", e)
                raise GoogleSheetsConnectionError(
                    "A conexão com os servidores do Google está instável. Verifique sua conexão com a internet e tente novamente."
                ) from e
            logger.error(f"Erro na sincronização: {str(e)}")
            return False

    def sync_data_combined(
        self,
        sheet_id: str,
        worksheet_name: str,
        entradas: List[Dict[str, Any]],
        saidas: List[Dict[str, Any]],
        start_row: int = 5,
        name_col: str = "K",
        value_col_entradas: str = "L",
        value_col_saidas: str = "M"
    ) -> bool:
        try:
            logger.info(f"Sincronizando padrão COMBINADO: {len(entradas)} entradas, {len(saidas)} saídas")

            sheet = self.get_sheet(sheet_id)
            if not sheet:
                return False

            worksheet = self.get_worksheet(sheet, worksheet_name)
            if not worksheet:
                return False

            all_transactions = sorted(
                entradas + saidas, key=lambda transaction: transaction["_source_index"]
            )

            if not all_transactions:
                logger.warning("Nenhuma transação para sincronizar")
                return False

            names_data = [
                [self._sanitize_value(transaction.get("nome", ""))]
                for transaction in all_transactions
            ]
            entrada_data = [
                [
                    str(self._sanitize_value(transaction["valor"]))
                    if transaction["valor"] > 0
                    else ""
                ]
                for transaction in all_transactions
            ]
            saida_data = [
                [
                    str(self._sanitize_value(abs(transaction["valor"])))
                    if transaction["valor"] < 0
                    else ""
                ]
                for transaction in all_transactions
            ]

            end_row = start_row + len(names_data) - 1
            worksheet.update(names_data, f"{name_col}{start_row}:{name_col}{end_row}")
            logger.debug(f"Nomes escritos em {name_col}{start_row}:{name_col}{end_row}")

            end_row = start_row + len(entrada_data) - 1
            worksheet.update(entrada_data, f"{value_col_entradas}{start_row}:{value_col_entradas}{end_row}")
            logger.debug(f"Entradas escritas em {value_col_entradas}{start_row}:{value_col_entradas}{end_row}")

            end_row = start_row + len(saida_data) - 1
            worksheet.update(saida_data, f"{value_col_saidas}{start_row}:{value_col_saidas}{end_row}")
            logger.debug(f"Saídas escritas em {value_col_saidas}{start_row}:{value_col_saidas}{end_row}")

            self._cached_transactions = entradas + saidas
            logger.info(f"Sincronização COMBINADA concluída: {len(all_transactions)} registros")
            return True

        except GoogleSheetsConnectionError:
            raise
        except Exception as e:
            if _is_connection_error(e):
                logger.warning("Conexão instável com os serviços do Google: %s", e)
                raise GoogleSheetsConnectionError(
                    "A conexão com os servidores do Google está instável. Verifique sua conexão com a internet e tente novamente."
                ) from e
            logger.error(f"Erro na sincronização combinada: {str(e)}")
            return False

    def get_cached_transactions(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        return self._cached_transactions[offset:offset + limit]

    @staticmethod
    def _sanitize_value(value: Any) -> str:
        if value is None:
            return ""

        value_str = str(value).strip()

        if len(value_str) > 1000:
            value_str = value_str[:1000]
            logger.warning(f"Valor truncado para 1000 caracteres")

        dangerous_starters = ['=', '+', '-', '@', '\t', '\n']

        if any(value_str.startswith(char) for char in dangerous_starters):
            value_str = "'" + value_str
            logger.debug(f"Valor sanitizado (caractere perigoso detectado)")

        return value_str
