from typing import Iterator, Optional
from datetime import datetime
from psycopg import connect
from psycopg.rows import dict_row
from src.models import LeadEvent


class PostgresSLARepository:
    def __init__(self, config: dict):
        self.config = config
        self._conn = None

    def _get_connection(self):
        if not self._conn or self._conn.closed:
            self._conn = connect(**self.config)
        return self._conn

    def fetch_events(
            self,
            lead_id: Optional[str] = None,
            date_from: Optional[datetime] = None,
            date_to: Optional[datetime] = None,
            manager_id: Optional[str] = None,
            qualification: Optional[str] = None,
            delivery_service: Optional[str] = None,
            assignment_type: Optional[str] = None
    ) -> Iterator[LeadEvent]:
        conn = self._get_connection()

        query = """
            SELECT 
                le.lead_id,
                et.event_code,
                le.event_timestamp,
                l.lead_pipeline_id as pipeline_id,
                la.user_id as manager_id,
                od.qualification,
                od.delivery_service,
                l.lifecycle_incomplete,
                l.outcome_unknown
            FROM lead_events le
            JOIN event_types et ON le.event_type_id = et.id
            JOIN leads l ON le.lead_id = l.lead_id
            LEFT JOIN order_details od ON l.lead_id = od.lead_id
            LEFT JOIN lead_assignments la ON l.lead_id = la.lead_id
            WHERE le.event_timestamp IS NOT NULL
        """

        params = []

        if assignment_type:
            query += " AND la.assignment_type = %s"
            params.append(assignment_type)
        if lead_id:
            query += " AND le.lead_id = %s"
            params.append(lead_id)
        if date_from:
            query += " AND le.event_timestamp >= %s"
            params.append(date_from)
        if date_to:
            query += " AND le.event_timestamp <= %s"
            params.append(date_to)
        if manager_id:
            query += " AND la.user_id = %s"
            params.append(manager_id)
        if qualification:
            query += " AND od.qualification = %s"
            params.append(qualification)
        if delivery_service:
            query += " AND od.delivery_service = %s"
            params.append(delivery_service)

        query += " ORDER BY le.lead_id, le.event_timestamp"

        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(query, params)
            for row in cur:
                yield LeadEvent(**row)

    def close(self):
        if self._conn and not self._conn.closed:
            self._conn.close()
