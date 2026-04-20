from typing import List
from psycopg2 import connect
from psycopg2.extras import execute_values


class DataLoaderRepository:
    def __init__(self, db_config: dict):
        self.config = db_config

    def bulk_upsert_leads(self, leads_data: List[dict]) -> int:
        """Вставляет или обновляет лиды (идемпотентно)"""
        if not leads_data:
            return 0

        query = """
            INSERT INTO leads (lead_id, lead_pipeline_id, sale_date, lifecycle_incomplete, outcome_unknown)
            VALUES %s
            ON CONFLICT (lead_id) DO NOTHING
        """
        values = [
            (
                l['lead_id'], l['lead_pipeline_id'], l['sale_date'],
                l['lifecycle_incomplete'], l['outcome_unknown']
            )
            for l in leads_data
        ]

        with connect(**self.config) as conn:
            with conn.cursor() as cur:
                execute_values(cur, query, values)
                return cur.rowcount

    def bulk_upsert_assignments(self, assignments_data: List[dict]) -> int:
        """Вставляет ответственных (менеджеров и доставку)"""
        if not assignments_data:
            return 0

        query = """
            INSERT INTO lead_assignments (lead_id, user_id, assignment_type)
            VALUES %s
            ON CONFLICT (lead_id, user_id, assignment_type) DO NOTHING
        """
        values = [(a['lead_id'], a['user_id'], a['type']) for a in assignments_data]

        with connect(**self.config) as conn:
            with conn.cursor() as cur:
                execute_values(cur, query, values)
                return cur.rowcount

    def bulk_upsert_events(self, events_data: List[dict]) -> int:
        """Вставляет события. Уникальность: (lead_id, event_type_id)"""
        if not events_data:
            return 0

        query = """
            INSERT INTO lead_events (lead_id, event_type_id, event_timestamp, user_id)
            VALUES %s
            ON CONFLICT (lead_id, event_type_id) DO NOTHING
        """
        values = [(e['lead_id'], e['event_type_id'], e['timestamp'], e.get('user_id')) for e in events_data]

        with connect(**self.config) as conn:
            with conn.cursor() as cur:
                execute_values(cur, query, values)
                return cur.rowcount

    def bulk_upsert_order_details(self, order_details_data: List[dict]) -> int:
        """Вставляет детали заказов"""
        if not order_details_data:
            return 0

        query = """
            INSERT INTO order_details (lead_id, qualification, delivery_service)
            VALUES %s
            ON CONFLICT (lead_id) DO NOTHING
        """
        values = [
            (od['lead_id'], od.get('qualification'), od.get('delivery_service'))
            for od in order_details_data
        ]

        with connect(**self.config) as conn:
            with conn.cursor() as cur:
                execute_values(cur, query, values)
                return cur.rowcount