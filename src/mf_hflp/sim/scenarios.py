from __future__ import annotations

import random
from typing import Any, Callable

from .models import Flow


BASE_COUNTS = {
    "outpatient": 320,
    "emergency_patient": 70,
    "inpatient_transfer": 90,
    "visitor": 150,
    "staff": 170,
    "clean_supply": 65,
    "medicine": 45,
    "blood_product": 12,
    "meal": 55,
    "clean_linen": 35,
    "dirty_linen": 30,
    "infectious_waste": 30,
    "general_waste": 25,
    "equipment": 16,
    "body_transport": 2,
}


HOURLY_WEIGHTS = {
    "outpatient": [0, 0, 0, 0, 0, 1, 4, 12, 28, 34, 30, 22, 10, 15, 26, 25, 18, 8, 3, 1, 0, 0, 0, 0],
    "emergency_patient": [4, 3, 3, 3, 3, 4, 5, 6, 8, 8, 8, 8, 7, 8, 9, 9, 9, 8, 8, 8, 7, 6, 5, 5],
    "inpatient_transfer": [0, 0, 0, 0, 1, 4, 10, 18, 24, 24, 20, 12, 7, 12, 20, 18, 10, 4, 2, 1, 0, 0, 0, 0],
    "visitor": [0, 0, 0, 0, 0, 0, 0, 1, 2, 4, 5, 6, 8, 10, 10, 12, 18, 28, 30, 18, 8, 3, 1, 0],
    "staff": [1, 1, 1, 1, 2, 5, 20, 35, 12, 6, 5, 5, 7, 8, 18, 25, 12, 8, 6, 5, 3, 2, 2, 1],
    "clean": [0, 0, 0, 0, 1, 4, 12, 20, 22, 20, 16, 10, 5, 8, 12, 10, 6, 3, 1, 0, 0, 0, 0, 0],
    "dirty": [2, 1, 1, 1, 2, 6, 8, 5, 3, 2, 2, 2, 2, 3, 3, 3, 4, 6, 9, 12, 16, 18, 12, 6],
    "equipment": [0, 0, 0, 0, 0, 1, 4, 10, 14, 16, 16, 10, 5, 8, 14, 14, 8, 3, 1, 0, 0, 0, 0, 0],
}


OUTPATIENT_CLINICS = ["D34", "D36", "D37", "D38", "D39", "D40", "D41", "D43", "D44"]
WARDS = ["D48", "D49", "D50", "D51", "D52", "D53"]
CLINICAL_DESTINATIONS = ["D1", "D4", "D11", "D18", "D28", "D31", "D32", "D34", "D36", "D44"]
STAFF_DESTINATIONS = ["D1", "D4", "D11", "D18", "D19", "D20", "D21", "D28", "D31", "D32", "D36", "D48", "D49", "D50"]


class ScenarioGenerator:
    def __init__(self, scenarios_config: dict[str, Any]) -> None:
        self.scenarios = {item["id"]: item for item in scenarios_config.get("scenarios", [])}

    def generate(self, scenario_id: str, seed: int, demand_scale: float) -> list[Flow]:
        if scenario_id not in self.scenarios:
            raise ValueError(f"unknown scenario: {scenario_id}")
        scenario = self.scenarios[scenario_id]
        rng = random.Random(seed)
        flows: list[Flow] = []
        multipliers = scenario.get("multipliers", {})
        builders: dict[str, Callable[[int, random.Random], Flow]] = {
            "outpatient": self._outpatient,
            "emergency_patient": self._emergency,
            "inpatient_transfer": self._inpatient,
            "visitor": self._visitor,
            "staff": self._staff,
            "clean_supply": self._clean_supply,
            "medicine": self._medicine,
            "blood_product": self._blood,
            "meal": self._meal,
            "clean_linen": self._clean_linen,
            "dirty_linen": self._dirty_linen,
            "infectious_waste": self._infectious_waste,
            "general_waste": self._general_waste,
            "equipment": self._equipment,
            "body_transport": self._body_transport,
        }
        counter = 1
        for flow_type, base_count in BASE_COUNTS.items():
            count = max(0, round(base_count * demand_scale * float(multipliers.get(flow_type, 1.0))))
            for _ in range(count):
                flow = builders[flow_type](counter, rng)
                flow.metadata["scenario_id"] = scenario_id
                flows.append(flow)
                counter += 1
        flows.sort(key=lambda item: (item.start_time, -item.priority_rank, item.id))
        return flows

    @staticmethod
    def _minute(rng: random.Random, profile: str) -> int:
        weights = HOURLY_WEIGHTS[profile]
        hour = rng.choices(range(24), weights=weights, k=1)[0]
        return hour * 60 + rng.randrange(60)

    @staticmethod
    def _scheduled(rng: random.Random, centers: list[int], jitter: int = 18) -> int:
        return min(1439, max(0, rng.choice(centers) + rng.randint(-jitter, jitter)))

    @staticmethod
    def _flow(
        index: int,
        flow_type: str,
        subtype: str,
        policy: str,
        priority: str,
        start: int,
        stops: list[str],
        dwell: list[int],
        speed: float,
        load: float,
        deadline: int | None,
        **metadata: Any,
    ) -> Flow:
        return Flow(
            id=f"F{index:06d}",
            flow_type=flow_type,
            subtype=subtype,
            route_policy=policy,
            priority=priority,
            start_time=start,
            stops=stops,
            dwell_after_stop=dwell,
            speed_units_per_min=speed,
            load_units=load,
            deadline_min=min(deadline, 1800) if deadline is not None else None,
            metadata=metadata,
        )

    def _outpatient(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "outpatient")
        clinic = rng.choice(OUTPATIENT_CLINICS)
        stops = ["MAIN_ENTRANCE", "D6", clinic]
        dwell = [0, rng.randint(3, 12), rng.randint(15, 35)]
        if rng.random() < 0.38:
            stops.append(rng.choice(["D4", "D11"]))
            dwell.append(rng.randint(10, 25))
        if rng.random() < 0.45:
            stops.append("PHARMACY")
            dwell.append(rng.randint(3, 12))
        stops.append("MAIN_ENTRANCE")
        dwell.append(0)
        return self._flow(i, "outpatient", "scheduled_clinic", "public", "normal", start, stops, dwell, 9.0, 1.0, start + 180)

    def _emergency(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "emergency_patient")
        severe = rng.random() < 0.28
        stops = ["EMERGENCY_ENTRANCE", "D1", rng.choice(["D4", "D11"])]
        dwell = [0, rng.randint(2, 8), rng.randint(6, 15)]
        stops.append(rng.choice(["D28", "D32"]) if severe else "D2")
        dwell.append(0)
        return self._flow(i, "emergency_patient", "resuscitation" if severe else "urgent_assessment", "emergency", "emergency" if severe else "urgent", start, stops, dwell, 11.0, 2.4 if severe else 1.4, start + (45 if severe else 90), bed_transport=severe)

    def _inpatient(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "inpatient_transfer")
        ward = rng.choice(WARDS)
        destination = rng.choice(["D4", "D11", "D28", "D32", "D56"])
        return self._flow(i, "inpatient_transfer", "bed" if rng.random() < 0.6 else "wheelchair", "clinical", "high", start, [ward, destination, ward], [0, rng.randint(12, 35), 0], 7.5, 2.2, start + 120)

    def _visitor(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "visitor")
        ward = rng.choice(WARDS)
        return self._flow(i, "visitor", "family_visit", "public", "routine", start, ["MAIN_ENTRANCE", "D6", ward, "MAIN_ENTRANCE"], [0, rng.randint(2, 8), rng.randint(25, 90), 0], 9.5, 1.0, None)

    def _staff(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "staff")
        target = rng.choice(STAFF_DESTINATIONS)
        return self._flow(i, "staff", rng.choice(["doctor", "nurse", "technician", "support"]), "staff", "normal", start, ["STAFF_ENTRANCE", "D10", target], [0, rng.randint(1, 5), 0], 11.5, 1.0, start + 45)

    def _clean_supply(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "clean")
        target = rng.choice(CLINICAL_DESTINATIONS + WARDS)
        return self._flow(i, "clean_supply", rng.choice(["consumables", "sterile_pack", "iv_fluids"]), "clean", "normal", start, ["SERVICE_ENTRANCE", "D12", target], [0, rng.randint(4, 10), 0], 6.5, 2.2, start + 75)

    def _medicine(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "clean")
        target = rng.choice(WARDS + ["D1", "D28", "D32", "D44"])
        urgent = rng.random() < 0.18
        return self._flow(i, "medicine", "cold_chain" if rng.random() < 0.2 else "ward_stock", "clean", "urgent" if urgent else "high", start, ["SERVICE_ENTRANCE", "PHARMACY", target], [0, rng.randint(2, 6), 0], 7.5, 1.5, start + (25 if urgent else 60))

    def _blood(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "clean")
        target = rng.choice(["D1", "D28", "D32", "D48", "D49", "D50"])
        return self._flow(i, "blood_product", "blood_component", "clinical", "urgent", start, ["BLOOD_BANK", target], [0, 0], 10.0, 1.0, start + 20)

    def _meal(self, i: int, rng: random.Random) -> Flow:
        start = self._scheduled(rng, [390, 690, 1020], 20)
        target = rng.choice(WARDS + ["D8"])
        return self._flow(i, "meal", "meal_cart", "clean", "normal", start, ["D12", target], [0, 0], 6.0, 2.8, start + 40)

    def _clean_linen(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "clean")
        target = rng.choice(WARDS + ["D18", "D28", "D32"])
        return self._flow(i, "clean_linen", "sealed_linen_cart", "clean", "normal", start, ["SERVICE_ENTRANCE", "D12", target], [0, rng.randint(3, 8), 0], 6.0, 2.5, start + 75)

    def _dirty_linen(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "dirty")
        source = rng.choice(WARDS + ["D18", "D28", "D32"])
        return self._flow(i, "dirty_linen", "sealed_dirty_linen", "dirty", "normal", start, [source, "D13", "WASTE_EXIT"], [0, rng.randint(2, 6), 0], 5.5, 2.6, start + 90)

    def _infectious_waste(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "dirty")
        source = rng.choice(WARDS + ["D1", "D11", "D18", "D28", "D32"])
        return self._flow(i, "infectious_waste", rng.choice(["infectious", "sharps", "pathological"]), "dirty", "high", start, [source, "D13", "WASTE_EXIT"], [0, rng.randint(3, 8), 0], 5.0, 2.2, start + 60, sealed_container=True)

    def _general_waste(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "dirty")
        source = rng.choice(WARDS + ["D8", "D19", "D20", "D21"])
        return self._flow(i, "general_waste", "municipal_waste", "dirty", "routine", start, [source, "D13", "WASTE_EXIT"], [0, rng.randint(2, 6), 0], 5.5, 2.3, start + 120)

    def _equipment(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "equipment")
        target = rng.choice(CLINICAL_DESTINATIONS + WARDS)
        return self._flow(i, "equipment", rng.choice(["portable_imaging", "infusion_pump", "maintenance"]), "clean", "high", start, ["D15", target, "D15"], [0, rng.randint(10, 35), 0], 5.0, 3.0, start + 120)

    def _body_transport(self, i: int, rng: random.Random) -> Flow:
        start = self._minute(rng, "dirty")
        source = rng.choice(WARDS + ["D32"])
        return self._flow(i, "body_transport", "concealed_transfer", "restricted", "high", start, [source, "MORGUE"], [0, 0], 5.0, 3.2, start + 60, privacy_required=True)
