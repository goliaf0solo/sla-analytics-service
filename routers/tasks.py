from fastapi import APIRouter, status, HTTPException, UploadFile, File, Form
from datetime import datetime
from app.try_yaml import config
from src.config import get_db_config
from src.repositories.services.sla_metrics_service import SLAMetricsService
from schemas.models_load import LeadRawData, LoadStatistics
from loader.data_loader_repository import DataLoaderRepository
from loader.data_loader_service import DataLoaderService
from typing import List, Optional
import csv
import io
import json

qualifications = ['А - лид', 'В - лид', 'С - лид']
delivery_services = ['СДЭК до ПВЗ','СДЭК до Двери','Почта']
config_db = get_db_config()
service = SLAMetricsService(config_db)

router = APIRouter(prefix="/api", tags=["Tasks"])

db_config = get_db_config()
data_repo = DataLoaderRepository(db_config)
data_service = DataLoaderService(data_repo)


@router.post("/data/load", response_model=LoadStatistics, status_code=status.HTTP_200_OK)
async def load_data(
        file: Optional[UploadFile] = File(None, description="CSV файл с данными"),
        json_data: Optional[str] = Form(None, description="JSON массив строк")
):
    """
    Загрузка датасета (CSV или JSON).
    Повторная загрузка без дублей (идемпотентность).
    """
    raw_rows: List[LeadRawData] = []

    try:
        # Сценарий 1: Загрузка JSON
        if json_data:
            try:
                data = json.loads(json_data)
                if isinstance(data, list):
                    raw_rows = [LeadRawData(**item) for item in data]
                else:
                    raw_rows = [LeadRawData(**data)]
            except json.JSONDecodeError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid JSON format: {str(e)}"
                )

        # Сценарий 2: Загрузка CSV файла
        elif file:
            if not file.filename.endswith('.csv'):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only CSV files are allowed"
                )

            contents = await file.read()
            # Пробуем разные кодировки
            for encoding in ['utf-8-sig', 'utf-8', 'cp1251']:
                try:
                    text = contents.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unable to decode file. Use UTF-8 or CP1251 encoding"
                )

            # Автоопределение разделителя
            sample = text[:4096]
            delimiter = ';' if sample.count(';') > sample.count(',') else ','

            csv_reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)

            for row_num, row in enumerate(csv_reader, start=2):
                try:
                    # Очистка ключей от пробелов и BOM
                    cleaned_row = {k.strip().lstrip('\ufeff'): v for k, v in row.items()}
                    validated = LeadRawData(**cleaned_row)
                    raw_rows.append(validated)
                except Exception as e:
                    # Пропускаем строки с ошибками валидации
                    continue

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Must provide either 'file' or 'json_data'"
            )

        if not raw_rows:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No valid data rows found"
            )

        result = data_service.process_batch(raw_rows)

        return LoadStatistics(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing  {str(e)}"
        )


@router.get("/sla/b2c/summary",status_code=status.HTTP_200_OK)
def get_b2c_summary(date_from: datetime, date_to: datetime, manager_id: str = None, qualification: str = None):
    if date_from > date_to:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Date_from must be before date_to')
    if qualification is not None and qualification not in qualifications:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Qualification must be one of {}'.format(qualifications))
    sla_1 = service.calc_sla1_reaction_time(date_from, date_to, manager_id, qualification)
    sla_2 = service.calc_sla2_to_assembly(date_from, date_to, manager_id, qualification)
    sla_3 = service.calc_sla3_assembly_to_delivery(date_from, date_to, manager_id, qualification)
    b2c_total = service.calc_b2c_total(date_from, date_to, manager_id, qualification)
    result = {
        "period" : {"from": date_from.date(), "to": date_to.date()},
        **({"manager_id": manager_id} if manager_id is not None else {}),
        **({"qualification": qualification} if qualification is not None else {}),
        "pipeline" : "b2c",
        "metrics" : {
            "sla1_reaction_time" : sla_1,
            "sla2_to_assembly" : sla_2,
            "sla3_assembly_to_delivery" : sla_3,
            "b2c_total" : b2c_total
        }
    }
    return result

@router.get("/sla/delivery/summary")
def get_delivery_summary(date_from: datetime, date_to: datetime, manager_id: str = None, delivery_service: str = None):
    if date_from > date_to:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Date_from must be before date_to')
    if delivery_service is not None and delivery_service not in delivery_services:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Delivery service must be one of {}'.format(delivery_services))
    sla_4 = service.calc_sla4_to_pvz(date_from, date_to, manager_id, delivery_service)
    sla_5 = service.calc_sla5_pvz_storage(date_from, date_to, manager_id, delivery_service)
    del_total = service.calc_del_total(date_from, date_to, manager_id, delivery_service)
    result = {
        "period": {"from": date_from.date(), "to": date_to.date()},
        **({"manager_id": manager_id} if manager_id is not None else {}),
        **({"delivery_service": delivery_service} if delivery_service is not None else {}),
        "pipeline": "delivery",
        "metrics": {
            "sla4_to_pvz": sla_4,
            "sla5_to_assembly": sla_5,
            "date_total": del_total
        }
    }
    return result

@router.get("/sla/full/summary")
def get_full_summary(date_from: datetime, date_to: datetime):
    if date_from > date_to:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Date_from must be before date_to')
    full_cycle = service.calc_full_cycle(date_from, date_to)
    result = {
        "period": {"from": date_from.date(), "to": date_to.date()},
        'metrics': full_cycle
    }
    return result

@router.get("/sla/b2c/by-manager")
def get_b2c_by_manager(date_from: datetime, date_to: datetime):
    return service.get_b2c_by_manager(date_from, date_to)

@router.get("/sla/delivery/by-manager")
def get_delivery_by_manager(date_from: datetime, date_to: datetime):
    return service.get_delivery_by_manager(date_from, date_to)

@router.get("/orders/{lead_id}/timeline")
def get_timeline_by_lead(lead_id: str):
    result = service.get_order_timeline(lead_id)
    if result['total_duration_min'] == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail='Lead has no timeline'.format(lead_id))
    return result

@router.get("/sla/config")
def get_sla_config():
    return config
