from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional
from datetime import datetime


class Transaction(BaseModel):
    # Modelo de transação extraída
    tipo: str = Field(..., description="Tipo: Pix, Débito, Crédito")
    status: str = Field(default="Aprovada", description="Status da transação")
    valor: float = Field(..., description="Valor da transação")
    nome: Optional[str] = Field(None, description="Nome da pessoa/empresa")
    data: Optional[str] = Field(None, description="Data da transação")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tipo": "Pix",
                "status": "Aprovada",
                "valor": 150.50,
                "nome": "João Silva",
                "data": "19 Set, 2026",
            }
        }
    )


class ProcessResult(BaseModel):
    # Resultado do processamento de PDF
    success: bool = Field(..., description="Se o processamento foi bem-sucedido")
    message: str = Field(..., description="Mensagem descritiva")
    transactions_count: int = Field(..., description="Total de transações extraídas")
    data: Optional[List[Transaction]] = Field(None, description="Lista de transações")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Dados extraídos com sucesso",
                "transactions_count": 5,
                "data": [
                    {
                        "tipo": "Pix",
                        "status": "Aprovada",
                        "valor": 100.00,
                        "nome": "Cliente X",
                        "data": "19 Set, 2026",
                    }
                ],
            }
        }
    )


class SyncRequest(BaseModel):
    # Requisição de sincronização com Google Sheets
    sheet_id: str = Field(..., description="ID da planilha Google")
    worksheet_name: str = Field(..., description="Nome da aba")
    transactions: List[Transaction] = Field(..., description="Transações a sincronizar")


class APIResponse(BaseModel):
    """Resposta padrão da API"""
    success: bool
    message: str
    data: Optional[dict] = None
