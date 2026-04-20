from typing import List, Dict, Optional
from datetime import datetime, timedelta
from statistics import mean, median
from itertools import groupby
from src.repositories.sla_repository import PostgresSLARepository
from src.models import LeadEvent
from src.config import get_sla_config


class SLAMetricsService:
    def __init__(self, db_config: dict):
        self.repo = PostgresSLARepository(db_config)
        self.config = get_sla_config()

    def _calc_percentile(self, values: List[float], p: float) -> float:
        """Расчёт 90-го перцентиля"""
        if not values:
            return 0.0
        sorted_v = sorted(values)
        k = (len(sorted_v) - 1) * (p / 100)
        f = int(k)
        c = min(f + 1, len(sorted_v) - 1)
        return sorted_v[f] + (sorted_v[c] - sorted_v[f]) * (k - f)

    def _calc_breach_distribution_minutes(self, values: List[float], sla_threshold: float, buckets: List[int]) -> Dict[
        str, int]:
        """Распределение нарушений для SLA-1 (минуты)"""
        breaches = [v for v in values if v > sla_threshold]
        return {
            f"up_to_{buckets[0]}min": sum(1 for v in breaches if v - sla_threshold <= buckets[0]),
            f"{buckets[0]}_to_{buckets[1]}min": sum(
                1 for v in breaches if buckets[0] < v - sla_threshold <= buckets[1]),
            f"over_{buckets[1]}min": sum(1 for v in breaches if v - sla_threshold > buckets[1])
        }

    def _calc_breach_distribution_days(self, values: List[float], sla_threshold: float, buckets: List[int]) -> Dict[
        str, int]:
        """Распределение нарушений для остальных (дни)"""
        breaches = [v for v in values if v > sla_threshold]
        return {
            f"up_to_{buckets[0]}day": sum(1 for v in breaches if v - sla_threshold <= buckets[0]),
            f"{buckets[0]}_to_{buckets[1]}days": sum(
                1 for v in breaches if buckets[0] < v - sla_threshold <= buckets[1]),
            f"over_{buckets[1]}days": sum(1 for v in breaches if v - sla_threshold > buckets[1])
        }

    def _aggregate_metrics(self, values: List[float], threshold: float, use_minutes: bool = True) -> Dict:
        """Расчёт всех агрегатов"""
        if not values:
            time_unit = "minutes" if use_minutes else "days"
            return {
                f"threshold_{time_unit}": threshold,
                "total_orders": 0,
                "met_count": 0,
                "met_percent": 0.0,
                "breach_count": 0,
                "breach_percent": 0.0,
                f"avg_{time_unit}": 0.0,
                f"median_{time_unit}": 0.0,
                f"p90_{time_unit}": 0.0,
                "breach_distribution": {}
            }

        met_count = sum(1 for v in values if v <= threshold)
        breach_count = len(values) - met_count
        total = len(values)

        buckets = self.config["breach_buckets"]["minutes"] if use_minutes else self.config["breach_buckets"]["days"]
        if use_minutes:
            breach_dist = self._calc_breach_distribution_minutes(values, threshold, buckets)
        else:
            breach_dist = self._calc_breach_distribution_days(values, threshold, buckets)

        time_unit = "minutes" if use_minutes else "days"
        return {
            f"threshold_{time_unit}": threshold,
            "total_orders": total,
            "met_count": met_count,
            "met_percent": round(met_count / total * 100, 1),
            "breach_count": breach_count,
            "breach_percent": round(breach_count / total * 100, 1),
            f"avg_{time_unit}": round(mean(values), 1),
            f"median_{time_unit}": round(median(values), 1),
            f"p90_{time_unit}": round(self._calc_percentile(values, 90), 1),
            "breach_distribution": breach_dist
        }

    def _get_events_for_period(self, date_from: datetime, date_to: datetime,
                               manager_id: Optional[str] = None,
                               qualification: Optional[str] = None,
                               delivery_service: Optional[str] = None) -> List[LeadEvent]:
        return list(self.repo.fetch_events(
            date_from=date_from, date_to=date_to,
            manager_id=manager_id,
            qualification=qualification,
            delivery_service=delivery_service
        ))

    def calc_sla1_reaction_time(self, date_from: datetime, date_to: datetime,
                                manager_id: Optional[str] = None,
                                qualification: Optional[str] = None) -> Dict:
        """SLA-1: sale_ts - lead_created_at ≤ 30 мин"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            qualification=qualification,
            assignment_type='B2C'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            created = next((e for e in evts if e.event_code == "created"), None)
            sale = next((e for e in evts if e.event_code == "sale"), None)

            if created and sale:
                delta_min = (sale.event_timestamp - created.event_timestamp).total_seconds() / 60
                if 0 <= delta_min <= 43200:
                    durations.append(delta_min)

        threshold = self.config["sla"]["b2c"]["reaction_minutes"]
        return self._aggregate_metrics(durations, threshold, use_minutes=True)

    def calc_sla2_to_assembly(self, date_from: datetime, date_to: datetime,
                              manager_id: Optional[str] = None,
                              qualification: Optional[str] = None) -> Dict:
        """SLA-2: assembly_date - sale_ts ≤ 4 часа"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            qualification=qualification,
            assignment_type='B2C'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            sale = next((e for e in evts if e.event_code == "sale"), None)
            assembly = next((e for e in evts if e.event_code == "assembly"), None)

            if sale and assembly:
                delta_min = (assembly.event_timestamp - sale.event_timestamp).total_seconds() / 60
                if 0 <= delta_min <= 43200:
                    durations.append(delta_min)

        threshold_hours = self.config["sla"]["b2c"]["to_assembly_hours"]
        threshold_min = threshold_hours * 60
        return self._aggregate_metrics(durations, threshold_min, use_minutes=True)

    def calc_sla3_assembly_to_delivery(self, date_from: datetime, date_to: datetime,
                                       manager_id: Optional[str] = None,
                                       qualification: Optional[str] = None) -> Dict:
        """SLA-3: handed_to_delivery_ts - assembly_date ≤ 1 день"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            qualification=qualification,
            assignment_type='B2C'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            assembly = next((e for e in evts if e.event_code == "assembly"), None)
            handoff = next((e for e in evts if e.event_code == "delivery_handoff"), None)

            if assembly and handoff:
                delta_days = (handoff.event_timestamp - assembly.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 30:
                    durations.append(delta_days)

        threshold = self.config["sla"]["b2c"]["assembly_to_delivery_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def calc_b2c_total(self, date_from: datetime, date_to: datetime,
                       manager_id: Optional[str] = None,
                       qualification: Optional[str] = None) -> Dict:
        """B2C-total: handed_to_delivery_ts - lead_created_at ≤ 2 дня"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            qualification=qualification,
            assignment_type='B2C'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            created = next((e for e in evts if e.event_code == "created"), None)
            handoff = next((e for e in evts if e.event_code == "delivery_handoff"), None)

            if created and handoff:
                delta_days = (handoff.event_timestamp - created.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 30:
                    durations.append(delta_days)

        threshold = self.config["sla"]["b2c"]["total_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def calc_sla4_to_pvz(self, date_from: datetime, date_to: datetime,
                         manager_id: Optional[str] = None,
                         delivery_service: Optional[str] = None) -> Dict:
        """SLA-4: issued_or_pvz_ts - handed_to_delivery_ts ≤ 5 дней"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            delivery_service=delivery_service,
            assignment_type='delivery'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete and not e.outcome_unknown]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            handoff = next((e for e in evts if e.event_code == "delivery_handoff"), None)
            issued = next((e for e in evts if e.event_code == "issued_to_pvz"), None)

            if handoff and issued:
                delta_days = (issued.event_timestamp - handoff.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 60:
                    durations.append(delta_days)

        threshold = self.config["sla"]["delivery"]["to_pvz_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def calc_sla5_pvz_storage(self, date_from: datetime, date_to: datetime,
                              manager_id: Optional[str] = None,
                              delivery_service: Optional[str] = None) -> Dict:
        """SLA-5: received/rejected_ts - issued_or_pvz_ts ≤ 7 дней"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            delivery_service=delivery_service,
            assignment_type='delivery'  # ← Важно!
        ))
        events = [e for e in events if not e.lifecycle_incomplete and not e.outcome_unknown]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            issued = next((e for e in evts if e.event_code == "issued_to_pvz"), None)
            received = next((e for e in evts if e.event_code in ["received", "rejected"]), None)

            if issued and received:
                delta_days = (received.event_timestamp - issued.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 60:
                    durations.append(delta_days)

        threshold = self.config["sla"]["delivery"]["pvz_storage_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def calc_del_total(self, date_from: datetime, date_to: datetime,
                       manager_id: Optional[str] = None,
                       delivery_service: Optional[str] = None) -> Dict:
        """DEL-total: closed_ts - handed_to_delivery_ts ≤ 14 дней"""
        events = list(self.repo.fetch_events(
            date_from=date_from,
            date_to=date_to,
            manager_id=manager_id,
            delivery_service=delivery_service,
            assignment_type='delivery'
        ))
        events = [e for e in events if not e.lifecycle_incomplete and not e.outcome_unknown]

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            handoff = next((e for e in evts if e.event_code == "delivery_handoff"), None)
            closed = next((e for e in evts if e.event_code == "closed"), None)

            if handoff and closed:
                delta_days = (closed.event_timestamp - handoff.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 60:
                    durations.append(delta_days)

        threshold = self.config["sla"]["delivery"]["total_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def calc_full_cycle(self, date_from: datetime, date_to: datetime) -> Dict:
        """FULL: closed_ts - lead_created_at ≤ 16 дней"""
        events = self._get_events_for_period(date_from, date_to)

        events.sort(key=lambda e: (e.lead_id, e.event_timestamp))
        durations = []

        for lead_id, group in groupby(events, key=lambda e: e.lead_id):
            evts = list(group)
            created = next((e for e in evts if e.event_code == "created"), None)
            closed = next((e for e in evts if e.event_code == "closed"), None)

            if created and closed:
                delta_days = (closed.event_timestamp - created.event_timestamp).total_seconds() / 86400
                if 0 <= delta_days <= 60:
                    durations.append(delta_days)

        threshold = self.config["sla"]["full_cycle_days"]
        return self._aggregate_metrics(durations, threshold, use_minutes=False)

    def get_b2c_by_manager(self, date_from: datetime, date_to: datetime) -> List[Dict]:
        """B2C метрики в разбивке по менеджерам"""
        events = self._get_events_for_period(date_from, date_to)
        events = [e for e in events if not e.lifecycle_incomplete and e.user_id]

        by_manager = {}
        for e in events:
            by_manager.setdefault(e.user_id, []).append(e)

        results = []
        for manager_id, mgr_events in by_manager.items():
            mgr_events.sort(key=lambda x: (x.lead_id, x.event_timestamp))
            durations = []

            for lead_id, group in groupby(mgr_events, key=lambda e: e.lead_id):
                evts = list(group)
                created = next((e for e in evts if e.event_code == "created"), None)
                sale = next((e for e in evts if e.event_code == "sale"), None)

                if created and sale:
                    delta_min = (sale.event_timestamp - created.event_timestamp).total_seconds() / 60
                    if 0 <= delta_min <= 43200:
                        durations.append(delta_min)

            threshold = self.config["sla"]["b2c"]["reaction_minutes"]
            metrics = self._aggregate_metrics(durations, threshold, use_minutes=True)

            results.append({
                "manager_id": manager_id,
                "metrics": metrics
            })

        return results

    def get_delivery_by_manager(self, date_from: datetime, date_to: datetime) -> List[Dict]:
        """Метрики доставки в разбивке по ответственным"""
        events = self._get_events_for_period(date_from, date_to)
        events = [e for e in events if not e.lifecycle_incomplete and not e.outcome_unknown and e.user_id]

        by_manager = {}
        for e in events:
            by_manager.setdefault(e.user_id, []).append(e)

        results = []
        for manager_id, mgr_events in by_manager.items():
            mgr_events.sort(key=lambda x: (x.lead_id, x.event_timestamp))
            durations = []

            for lead_id, group in groupby(mgr_events, key=lambda e: e.lead_id):
                evts = list(group)
                handoff = next((e for e in evts if e.event_code == "delivery_handoff"), None)
                received = next((e for e in evts if e.event_code == "received"), None)

                if handoff and received:
                    delta_days = (received.event_timestamp - handoff.event_timestamp).total_seconds() / 86400
                    if 0 <= delta_days <= 60:
                        durations.append(delta_days)

            threshold = self.config["sla"]["delivery"]["total_days"]
            metrics = self._aggregate_metrics(durations, threshold, use_minutes=False)

            results.append({
                "manager_id": manager_id,
                "metrics": metrics
            })

        return results


    def get_order_timeline(self, lead_id: str) -> Dict:
        """Временная линия конкретной сделки"""
        events = list(self.repo.fetch_events(lead_id=lead_id))
        events.sort(key=lambda x: x.event_timestamp)

        if not events:
            return {"lead_id": lead_id, "timeline": [], "total_duration_min": 0}

        timeline = []
        threshold_min = self.config["sla"]["b2c"]["reaction_minutes"]

        for i, evt in enumerate(events):
            prev_ts = events[i - 1].event_timestamp if i > 0 else evt.event_timestamp
            duration_min = (evt.event_timestamp - prev_ts).total_seconds() / 60

            is_breach = False
            if evt.event_code == "sale" and i > 0:
                is_breach = duration_min > threshold_min

            timeline.append({
                "stage": evt.event_code,
                "timestamp": evt.event_timestamp.isoformat(),
                "duration_from_prev_min": round(duration_min, 1) if i > 0 else 0.0,
                "sla_breach": is_breach
            })

        total_min = (events[-1].event_timestamp - events[0].event_timestamp).total_seconds() / 60

        return {
            "lead_id": lead_id,
            "timeline": timeline,
            "total_duration_min": round(total_min, 1)
        }


    def get_sla_config(self) -> Dict:
        """Текущие нормативы SLA из конфига"""
        return self.config

    def close(self):
        self.repo.close()