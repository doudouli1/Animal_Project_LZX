"""One modeless window for faults observed during a running experiment."""

from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QHeaderView, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from public.system_health import HealthState
from public.system_health.faults import MODULE_LABELS, display_health_scope


class SensorFaultDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("实验故障提醒")
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.resize(900, 360)
        self._events = {}
        layout = QVBoxLayout(self)
        title = QLabel("实验运行中检测到故障，请检查对应设备或连接。")
        title.setStyleSheet("color: #c3313b; font-size: 16px; font-weight: bold;")
        layout.addWidget(title)
        layout.addWidget(QLabel("本窗口不会暂停实验。关闭后，未恢复的故障仍可在顶部告警中查看。"))
        self.table = QTableWidget(0, 5, self)
        self.table.setHorizontalHeaderLabels(["发生时间", "通道", "模块", "故障原因", "状态"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        button = QPushButton("知道了")
        button.clicked.connect(self.close)
        layout.addWidget(button)

    def update_faults(self, new_faults, snapshots):
        if new_faults and not self.isVisible():
            self._events.clear()
        for item in new_faults:
            self._events[item.key] = item
        current = {item.key: item for item in snapshots}
        self.table.setRowCount(len(self._events))
        for row, (key, first) in enumerate(self._events.items()):
            item = current.get(key, first)
            module = str(item.metrics.get("gas_module") or item.metrics.get("module") or "").upper()
            label = MODULE_LABELS.get(module) or {
                "data_storage": "数据存储", "deep_camera": "轨迹相机",
                "infrared_camera": "红外相机", "monitor_collection": "传感器采集",
                "gas_path": "气路", "trajectory": "轨迹识别",
            }.get(item.component, item.component)
            reason = {
                "modbus_read_failed": "读取失败，请检查设备供电、串口及连接线路。",
                "data_stale": "长时间未收到有效数据，请检查设备及连接。",
                "process_heartbeat_timeout": "采集服务长时间未响应。",
            }.get(item.reason_code, item.message or item.reason_code)
            scope = display_health_scope(item)
            scope = "参考气" if scope in {"CH00", "reference"} else "全局" if scope == "global" else scope
            state = "已恢复" if not item.enabled or item.state == HealthState.NORMAL else "故障未恢复"
            values = [datetime.fromtimestamp(first.observed_at).strftime("%Y-%m-%d %H:%M:%S"), scope, label, reason, state]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.table.setItem(row, column, cell)
        for column in (0, 1, 2, 4):
            self.table.resizeColumnToContents(column)
        self.table.resizeRowsToContents()
        if new_faults:
            self.show()
            self.raise_()
            self.activateWindow()
