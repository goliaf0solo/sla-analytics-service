from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from datetime import datetime


class LeadRawData(BaseModel):
    """Модель одной строки датасета для валидации"""
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True, extra='ignore')

    lead_id: str

    lead_created_at: Optional[float] = Field(None, alias="lead_created_at")
    sale_ts: Optional[float] = Field(None, alias="sale_ts")
    lead_assembly_ts: Optional[float] = Field(None, alias="lead_Дата перехода в Сборку")
    handed_to_delivery_ts: Optional[float] = Field(None, alias="handed_to_delivery_ts")
    issued_or_pvz_ts: Optional[float] = Field(None, alias="issued_or_pvz_ts")
    received_ts: Optional[float] = Field(None, alias="received_ts")
    rejected_ts: Optional[float] = Field(None, alias="rejected_ts")
    closed_ts: Optional[float] = Field(None, alias="closed_ts")

    delivery_handoff_ts: Optional[float] = Field(None, alias="delivered_to_carrier_ts")

    lead_responsible_user_id: Optional[str] = Field(None, alias="lead_responsible_user_id")
    delivery_responsible_user_id: Optional[str] = Field(None, alias="lead_Ответственный за доставку")
    qualification: Optional[str] = Field(None, alias="lead_Квалификация лида")
    delivery_service: Optional[str] = Field(None, alias="lead_Служба доставки")
    lifecycle_incomplete: bool = False
    outcome_unknown: bool = False

    lead_pipeline_id: Optional[int] = Field(None, alias="lead_pipeline_id")
    sale_date: Optional[str] = Field(None, alias="sale_date")  # YYYY-MM-DD


class LoadStatistics(BaseModel):
    """Формат ответа API"""
    loaded: int
    updated: int
    skipped_duplicates: int
    skipped_errors: int
    errors: List[str] = []