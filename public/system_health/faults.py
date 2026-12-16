"""Device status interpretation and per-episode fault notifications."""

import math

from .models import ExperimentRunState, HealthState


MODULE_LABELS = {
    "UFC": "流量控制模块", "UGC": "二氧化碳传感器", "ZOS": "氧气传感器",
    "WM": "体重称重模块", "DWM": "食物称重模块", "EM": "饮水称重模块",
    "ENM": "环境传感器模块",
}


def display_health_scope(snapshot):
    scope = str(snapshot.scope)
    return scope.split("/", 1)[0] if scope.startswith(("CH", "reference/", "global/")) else scope


def assess_sensor_status(module, function_code, items):
    """Return (explicit problems, has a recognised status observation).

    UGC FC02 uses 0=normal, 1=fault, 2=over-range, 3=warming.
    Parsed measurement/status flags use 1=normal, 0=fault instead.
    A response without status evidence cannot recover a device fault.
    """
    problems, observed = [], False
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        description, value = str(item.get("desc", "")), item.get("value")
        if value is None:
            continue
        if "故障码" in description:
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(number):
                continue
            observed = True
            if number != 0:
                problems.append(f"{description}：{value}")
        elif "传感器状态" in description:
            text = str(value).strip().lower()
            if text in {"正常", "normal", "ok", "true"}:
                observed = True
            elif text in {"故障", "错误", "fault", "error", "false", "超量程"}:
                observed = True
                problems.append(f"{description}：{value}")
            else:
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    continue
                try:
                    code = int(str(function_code), 16)
                except (TypeError, ValueError):
                    code = -1
                if module == "UGC" and code == -1:
                    continue
                if module == "UGC" and code == 2:
                    normal, faulty = number == 0, number in {1, 2}
                else:
                    normal, faulty = number == 1, number == 0
                observed = observed or normal or faulty
                if faulty:
                    problems.append(f"{description}：{value}")
    return problems, observed


class FaultNotificationTracker:
    """Notify once until the same component/scope has explicitly recovered."""

    def __init__(self):
        self._notified = set()

    def update(self, snapshots, run_state):
        if run_state != ExperimentRunState.RUNNING:
            self._notified.clear()
            return []
        active = {item.key for item in snapshots if item.enabled and item.state not in {
            HealthState.NORMAL, HealthState.UNKNOWN,
        }}
        self._notified.intersection_update(active)
        fresh = [item for item in snapshots if item.enabled and item.state == HealthState.FAULT
                 and item.key not in self._notified]
        self._notified.update(item.key for item in fresh)
        return fresh
