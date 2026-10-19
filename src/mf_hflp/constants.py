from __future__ import annotations

FLOW_CLASSES = ("P", "S", "M", "W")
FLOW_CLASS_NAMES = {
    "P": "患者与访客流",
    "S": "医护人员流",
    "M": "清洁物资流",
    "W": "污物与感染性废物流",
}
FLOW_POLICY = {
    "P": "public",
    "S": "staff",
    "M": "clean",
    "W": "dirty",
}
FLOW_CLASS_COLOURS = {
    "P": "#2563eb",
    "S": "#16a34a",
    "M": "#f59e0b",
    "W": "#dc2626",
}
FLOW_TYPE_TO_CLASS = {
    "outpatient": "P",
    "emergency_patient": "P",
    "inpatient_transfer": "P",
    "visitor": "P",
    "staff": "S",
    "clean_supply": "M",
    "medicine": "M",
    "blood_product": "M",
    "meal": "M",
    "clean_linen": "M",
    "equipment": "M",
    "dirty_linen": "W",
    "infectious_waste": "W",
    "general_waste": "W",
    "body_transport": "W",
}
VIRTUAL_STOP_ANCHORS = {
    "MAIN_ENTRANCE": "D6",
    "EMERGENCY_ENTRANCE": "D16",
    "STAFF_ENTRANCE": "D10",
    "SERVICE_ENTRANCE": "D12",
    "WASTE_EXIT": "D13",
    "PHARMACY": "D12",
    "BLOOD_BANK": "D11",
    "MORGUE": "D13",
}

