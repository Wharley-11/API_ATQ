from fastapi import FastAPI, APIRouter, status, Depends, HTTPException, File, UploadFile, Query, Form
from typing import List, Optional
import logging
import json 
import re

from app.services.sheets.sheets_service import GoogleSheetsConnectionError, SheetsService
from app.services.presets.presets import  PRESETS
from app.services.sheets.pdf_service import PDFService
from app.schemas.sheets import (ProcessResult, Transaction)
from app.utils.deps import require_role
from app.utils.security import AuthenticatedUser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

router = APIRouter(prefix="/api-sheets", tags=["Sheets-Fuctions"])

pdf_service = PDFService()
sheets_service = SheetsService()

def extract_sales_report_transactions(pdf_content: bytes) -> List[dict]:
    reader = pdf_service.extract_dados_from_file(pdf_content)
    dados, limites_pagina = pdf_service.extract_dados(reader)
    data_por_item = pdf_service.extract_calendar(dados, limites_pagina)
    anchors = pdf_service.anchor_dados(dados)
    approved_indices = [
        index for index, item in enumerate(dados) if item == "Aprovada"
    ]
    if len(anchors) != len(approved_indices):
        raise ValueError("Não foi possível alinhar os dados do relatório de vendas")

    anchor_dates = [data_por_item[index] for index in approved_indices]
    valores_entrada, valores_saida, datas_entrada, datas_saida = (
        pdf_service.infinite_date_processing(anchors, anchor_dates)
    )
    anchors_entrada = [
        anchor for anchor in anchors if anchor["valor"].startswith("+")
    ]
    anchors_saida = [
        anchor for anchor in anchors if anchor["valor"].startswith("-")
    ]
    source_indices_entrada = [
        index
        for anchor, index in zip(anchors, approved_indices)
        if anchor["valor"].startswith("+")
    ]
    source_indices_saida = [
        index
        for anchor, index in zip(anchors, approved_indices)
        if anchor["valor"].startswith("-")
    ]

    if (
        len(anchors_entrada) != len(valores_entrada)
        or len(anchors_saida) != len(valores_saida)
        or len(valores_entrada) != len(datas_entrada)
        or len(valores_saida) != len(datas_saida)
    ):
        raise ValueError("Não foi possível alinhar valores e datas do relatório de vendas")

    def build_transactions(anchors, values, dates, source_indices):
        transactions = []
        for anchor, value, date, source_index in zip(
            anchors, values, dates, source_indices
        ):
            tipo = anchor["tipo"]
            if not isinstance(tipo, str) or not tipo:
                raise ValueError("Tipo de transação não reconhecido no relatório de vendas")

            numeric_value = re.sub(r"[^0-9.+-]", "", value)
            if numeric_value.count(".") > 1:
                integer_part, decimal_part = numeric_value.rsplit(".", 1)
                numeric_value = integer_part.replace(".", "") + "." + decimal_part

            try:
                amount = float(numeric_value)
            except ValueError as error:
                raise ValueError(
                    f"Valor inválido no relatório de vendas: {value}"
                ) from error

            transactions.append(
                {
                    "tipo": tipo,
                    "status": anchor["status"],
                    "nome": "",
                    "valor": amount,
                    "data": date,
                    "_source_index": source_index,
                }
            )
        return transactions

    return build_transactions(
        anchors_entrada,
        valores_entrada,
        datas_entrada,
        source_indices_entrada,
    ) + build_transactions(
        anchors_saida,
        valores_saida,
        datas_saida,
        source_indices_saida,
    )


@router.post("/presets", status_code=status.HTTP_201_CREATED) #sheets_pdf_fuction
async def get_presets():
    return list(PRESETS.keys())

PDF_TYPES = {
    1: "Extrato bancário Infinite Pay",
    2: "Relatório de Vendas Infinite Pay",
}

@router.get("/pdf-types", status_code=status.HTTP_201_CREATED)
async def get_pdf_types() -> List[dict]:
    return [{"id": pdf_type, "label": label} for pdf_type, label in PDF_TYPES.items()]

@router.post("/process-preset", status_code=status.HTTP_201_CREATED)
async def process_preset(
    preset_name: str = Query(..., description="Nome do preset"),
    pdf_type: int = Query(..., description="ID do tipo de PDF"),
    file: UploadFile = File(..., description="Arquivo PDF"),
    user: AuthenticatedUser = Depends(require_role(3))
) -> ProcessResult:
    try:
        # Validar preset
        if preset_name not in PRESETS:
            raise ValueError(f"Preset não encontrado: {preset_name}")

        preset_config = PRESETS[preset_name]

        # Ler arquivo PDF em memória
        pdf_content = await file.read()
        if not pdf_content:
            raise ValueError("Arquivo PDF vazio")

        if pdf_type == 1:
            reader = pdf_service.extract_dados_from_file(pdf_content)
            dados, limites_pagina = pdf_service.extract_dados(reader)
            
            data_por_item = pdf_service.extract_calendar(dados, limites_pagina)
            
            entradas, saidas = pdf_service.process_statement_transactions(
                dados, data_por_item
            )

        elif pdf_type == 2:
            transacoes = extract_sales_report_transactions(pdf_content)
            entradas = [transaction for transaction in transacoes if transaction["valor"] > 0]
            saidas = [transaction for transaction in transacoes if transaction["valor"] < 0]
        else:
            raise ValueError(f"Tipo de PDF não suportado: {pdf_type}")
        
        if pdf_type == 1:
            transacoes = entradas + saidas
        if not transacoes:
            raise ValueError("Nenhuma transação reconhecida no PDF")

        # Sincronizar com Google Sheets
        sheet_id = preset_config["sheet_id"]
        worksheet_name = preset_config["worksheet_name"]

        # Selecionar a estratégia de escrita pelo modo definido no preset.
        modo = preset_config.get("modo")
        if modo == 2:
            # Padrão Pida/Calourada
            combined_config = preset_config["combined"]
            
            success = sheets_service.sync_data_combined(
                sheet_id=sheet_id,
                worksheet_name=worksheet_name,
                entradas=entradas,
                saidas=saidas,
                start_row=combined_config.get("start_row", 5),
                name_col=combined_config.get("name_col", "K"),
                value_col_entradas=combined_config.get("value_col_entradas", "L"),
                value_col_saidas=combined_config.get("value_col_saidas", "M")
            )
        elif modo == 1:
            # Padrão Planilha Geral (entradas/saídas separadas)
            entradas_config = preset_config.get("entradas", {})
            saidas_config = preset_config.get("saidas", {})

            # Sincronizar entradas
            if entradas:
                success_entradas = sheets_service.sync_data(
                    sheet_id=sheet_id,
                    worksheet_name=worksheet_name,
                    transactions=entradas,
                    start_row=entradas_config.get("start_row", 3),
                    name_col=entradas_config.get("name_col", "A"),
                    value_col=entradas_config.get("value_col", "C"),
                    date_col=entradas_config.get("date_col", "D")
                )
            else:
                success_entradas = True

            # Sincronizar saídas
            if success_entradas and saidas:
                success_saidas = sheets_service.sync_data(
                    sheet_id=sheet_id,
                    worksheet_name=worksheet_name,
                    transactions=saidas,
                    start_row=saidas_config.get("start_row", 3),
                    name_col=saidas_config.get("name_col", "E"),
                    value_col=saidas_config.get("value_col", "G"),
                    date_col=saidas_config.get("date_col", "I")
                )
            elif not saidas:
                success_saidas = True
            else:
                success_saidas = False

            success = success_entradas and success_saidas
        else:
            raise ValueError(f"Modo de preset não suportado: {modo}")

        if not success:
            raise Exception("Falha ao sincronizar com Google Sheets")

        return ProcessResult(
            success=True,
            message="Sucesso",
            transactions_count=len(transacoes),
            data=[
                Transaction(
                    **{
                        key: value
                        for key, value in transaction.items()
                        if key != "_source_index"
                    }
                )
                for transaction in transacoes
            ]
        )

    except GoogleSheetsConnectionError as e:
        logger.error(f"Conexão instável com os servidores do Google: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        logger.error(f"Erro de validação: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Erro no processamento: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/process-advanced")
async def process_advanced(
    sheet_id: str = Query(..., description="ID da planilha Google Sheets"),
    worksheet_name: str = Query(..., description="Nome da aba"),
    pdf_type: int = Query(..., ge=1, le=2, description="ID do tipo de PDF"),
    file: UploadFile = File(..., description="Arquivo PDF"),
    start_row: Optional[int] = Form(
        None, ge=1, description="Linha inicial da planilha de inserção de dados"
    ),
    column_configs: str = Form(..., description="Lista JSON das colunas configuradas"),
    user: AuthenticatedUser = Depends(require_role(3))
) -> ProcessResult:
    try:
        configs = json.loads(column_configs)
        if not isinstance(configs, list) or not configs:
            raise ValueError("column_configs deve ser uma lista JSON não vazia")

        valid_categories = {"income", "expenses"}
        valid_fields = {"transaction_type", "name", "amount", "date"}
        configured_columns = set()
        configs_by_category = {
            category: {} for category in valid_categories
        }
        for config in configs:
            if not isinstance(config, dict):
                raise ValueError("Cada configuração de coluna deve ser um objeto")

            column = config.get("column")
            category = config.get("category")
            field = config.get("field")
            if not isinstance(column, str) or not column.isalpha() or not column.isupper():
                raise ValueError(f"Coluna inválida: {column}")
            if not isinstance(category, str) or category not in valid_categories:
                raise ValueError(f"Categoria inválida para a coluna {column}: {category}")
            if not isinstance(field, str) or field not in valid_fields:
                raise ValueError(f"Campo inválido para a coluna {column}: {field}")
            if column in configured_columns:
                raise ValueError(f"Coluna configurada mais de uma vez: {column}")

            configured_columns.add(column)
            configs_by_category[category].setdefault(field, []).append(column)

        # Validar parâmetros
        if not sheet_id or not worksheet_name or not pdf_type:
            raise ValueError("sheet_id, worksheet_name e pdf_type são obrigatórios")
        effective_start_row = start_row if start_row is not None else 3

        # Ler arquivo PDF
        pdf_content = await file.read()
        if not pdf_content:
            raise ValueError("Arquivo PDF vazio")

        # Extrair dados
        if pdf_type == 1:
            transactions = pdf_service.extract_transactions(pdf_content, pdf_type)
        elif pdf_type == 2:
            transactions = extract_sales_report_transactions(pdf_content)
        else:
            raise ValueError(f"Tipo de PDF não suportado: {pdf_type}")

        if not transactions:
            raise ValueError("Nenhuma transação extraída do PDF")

        # Separar em entradas/saídas
        entradas = [t for t in transactions if t.get("valor", 0) > 0]
        saidas = [t for t in transactions if t.get("valor", 0) < 0]

        category_transactions = {
            "income": entradas,
            "expenses": saidas,
        }
        for category, category_data in category_transactions.items():
            if category_data and not configs_by_category[category]:
                raise ValueError(
                    f"Há transações para {category}, mas nenhuma coluna foi configurada"
                )

        sync_results = []
        for category, category_configs in configs_by_category.items():
            category_data = category_transactions[category]
            if not category_data:
                continue

            sync_results.append(
                sheets_service.sync_data(
                    sheet_id=sheet_id,
                    worksheet_name=worksheet_name,
                    transactions=category_data,
                    start_row=effective_start_row,
                    name_col=category_configs.get("name"),
                    value_col=category_configs.get("amount"),
                    date_col=category_configs.get("date"),
                    transaction_type_col=category_configs.get("transaction_type"),
                )
            )

        if not all(sync_results):
            raise Exception("Falha ao sincronizar com Google Sheets")

        return ProcessResult(
            success=True,
            message=f"Processamento concluído: {len(entradas)} entradas e {len(saidas)} saídas sincronizadas",
            transactions_count=len(transactions),
            data=[
                Transaction(
                    **{
                        key: value
                        for key, value in transaction.items()
                        if key != "_source_index"
                    }
                )
                for transaction in transactions
            ]
        )

    except GoogleSheetsConnectionError as e:
        logger.error(f"Conexão instável com os servidores do Google: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        logger.error(f"Erro de validação: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Erro no processamento: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/transactions")
async def get_transactions(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
    """
    Retorna transações em cache (última extração)
    
    Args:
        limit: Número máximo de registros (1-500)
        offset: Deslocamento
        
    Returns:
        Lista de transações
    """
    transactions = sheets_service.get_cached_transactions(limit, offset)
    return {
        "transactions": transactions,
        "total": len(transactions),
        "limit": limit,
        "offset": offset
    }
