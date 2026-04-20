from typing import List, Dict
from schemas.models_load import LeadRawData
from loader.data_loader_repository import DataLoaderRepository
from datetime import datetime


class DataLoaderService:
    def __init__(self, repo: DataLoaderRepository):
        self.repo = repo
        self.event_type_cache = {
            "created": 1,
            "sale": 2,
            "assembly": 3,
            "delivery_handoff": 4,
            "issued_to_pvz": 5,
            "received": 6,
            "rejected": 7,
            "closed": 8
        }

    def process_batch(self, raw_data: List[LeadRawData]) -> dict:
        loaded_count = 0
        skipped_dups = 0
        skipped_errors = 0
        errors = []

        seen_leads = set()
        unique_leads = []

        for item in raw_data:
            if item.lead_id in seen_leads:
                skipped_dups += 1
                continue
            seen_leads.add(item.lead_id)
            unique_leads.append(item)

        leads_payload = []
        assignments_payload = []
        events_payload = []
        order_details_payload = []

        for lead in unique_leads:
            try:
                leads_payload.append({
                    "lead_id": lead.lead_id,
                    "lead_pipeline_id": lead.lead_pipeline_id,
                    "sale_date": lead.sale_date,
                    "lifecycle_incomplete": lead.lifecycle_incomplete,
                    "outcome_unknown": lead.outcome_unknown
                })

                if lead.lead_responsible_user_id:
                    assignments_payload.append({
                        "lead_id": lead.lead_id,
                        "user_id": str(lead.lead_responsible_user_id),
                        "type": "B2C"
                    })

                if lead.delivery_responsible_user_id:
                    assignments_payload.append({
                        "lead_id": lead.lead_id,
                        "user_id": str(lead.delivery_responsible_user_id),
                        "type": "delivery"
                    })

                event_mappings = [
                    (lead.lead_created_at, "created"),
                    (lead.sale_ts, "sale"),
                    (lead.lead_assembly_ts, "assembly"),
                    (lead.handed_to_delivery_ts, "delivery_handoff"),
                    (lead.issued_or_pvz_ts, "issued_to_pvz"),
                    (lead.received_ts, "received"),
                    (lead.rejected_ts, "rejected"),
                    (lead.closed_ts, "closed"),
                    (lead.delivery_handoff_ts, "delivery_handoff"),  # Альтернативное имя
                ]

                for timestamp, event_code in event_mappings:
                    if timestamp is not None:
                        events_payload.append({
                            "lead_id": lead.lead_id,
                            "event_type_id": self._get_event_type_id(event_code),
                            "timestamp": datetime.fromtimestamp(timestamp),
                            "user_id": None
                        })

                if lead.qualification or lead.delivery_service:
                    order_details_payload.append({
                        "lead_id": lead.lead_id,
                        "qualification": lead.qualification,
                        "delivery_service": lead.delivery_service
                    })

            except Exception as e:
                skipped_errors += 1
                errors.append(f"Lead {lead.lead_id}: {str(e)}")

        leads_inserted = self.repo.bulk_upsert_leads(leads_payload)
        assignments_inserted = self.repo.bulk_upsert_assignments(assignments_payload)
        events_inserted = self.repo.bulk_upsert_events(events_payload)
        order_details_inserted = self.repo.bulk_upsert_order_details(order_details_payload)

        loaded_count = len(unique_leads) - skipped_errors

        return {
            "loaded": loaded_count,
            "updated": 0,
            "skipped_duplicates": skipped_dups,
            "skipped_errors": skipped_errors,
            "errors": errors[:10]
        }

    def _get_event_type_id(self, code: str) -> int:
        """Получение ID типа события из кэша"""
        return self.event_type_cache.get(code, 1)