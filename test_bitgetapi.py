import sys
import json
import time
import queue
import asyncio
from dataclasses import dataclass

import websockets
import pyqtgraph as pg

from PySide6.QtCore import QRectF, QPointF, QTimer, QThread, Signal
from PySide6.QtGui import QPainter, QPicture
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


# =========================
# Konfiguration
# =========================

WS_URL = "wss://ws.bitget.com/v2/ws/public"
SYMBOL = "BTCUSDT"
INST_TYPE = "USDT-FUTURES"
CHANNEL = "trade"

CANDLE_INTERVAL_SECONDS = 5
UI_REFRESH_MS = 250
MAX_COMPLETED_CANDLES = 300


# =========================
# Datenmodelle
# =========================

@dataclass
class Trade:
    ts_ms: int
    price: float
    size: float
    side: str
    trade_id: str


@dataclass
class Candle:
    start_ts: int  # Sekunden-Bucketstart
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


# =========================
# Candle Aggregator
# =========================

class CandleAggregator:
    def __init__(self, interval_seconds: int = 5, max_completed: int = 300):
        self.interval_seconds = interval_seconds
        self.max_completed = max_completed
        self.completed: list[Candle] = []
        self.current: Candle | None = None

    def _get_bucket_start(self, timestamp_s: float) -> int:
        return int(timestamp_s // self.interval_seconds) * self.interval_seconds

    def update_trade(self, trade: Trade) -> Candle | None:
        """
        Verarbeitet einen einzelnen Trade.
        Gibt eine abgeschlossene Candle zurück, wenn ein Intervallwechsel passiert.
        """
        timestamp_s = trade.ts_ms / 1000.0
        bucket = self._get_bucket_start(timestamp_s)

        if self.current is None:
            self.current = Candle(
                start_ts=bucket,
                open=trade.price,
                high=trade.price,
                low=trade.price,
                close=trade.price,
                volume=trade.size,
            )
            return None

        if bucket == self.current.start_ts:
            self.current.high = max(self.current.high, trade.price)
            self.current.low = min(self.current.low, trade.price)
            self.current.close = trade.price
            self.current.volume += trade.size
            return None

        closed = self.current
        self.completed.append(closed)

        if len(self.completed) > self.max_completed:
            self.completed = self.completed[-self.max_completed:]

        self.current = Candle(
            start_ts=bucket,
            open=trade.price,
            high=trade.price,
            low=trade.price,
            close=trade.price,
            volume=trade.size,
        )

        return closed

    def get_price_range(self) -> tuple[float, float]:
        candles = self.completed[:]
        if self.current is not None:
            candles.append(self.current)

        if not candles:
            return 0.0, 1.0

        low = min(c.low for c in candles)
        high = max(c.high for c in candles)

        if low == high:
            low -= 1.0
            high += 1.0

        return low, high


# =========================
# Historische Candles
# =========================

class HistoricalCandlesItem(pg.GraphicsObject):
    def __init__(self, candles=None):
        super().__init__()
        self.candles = candles or []
        self.picture = QPicture()
        self.candle_width = 0.7
        self._generate_picture()

    def set_candles(self, candles):
        self.prepareGeometryChange()
        self.candles = candles
        self._generate_picture()
        self.update()

    def append_candle(self, candle: Candle):
        self.prepareGeometryChange()
        self.candles.append(candle)
        self._generate_picture()
        self.update()

    def _draw_one_candle(self, painter: QPainter, x: float, candle: Candle):
        o = candle.open
        h = candle.high
        l = candle.low
        c = candle.close

        if c >= o:
            pen = pg.mkPen((0, 170, 0), width=1)
            brush = pg.mkBrush((0, 170, 0))
            top = c
            bottom = o
        else:
            pen = pg.mkPen((200, 0, 0), width=1)
            brush = pg.mkBrush((200, 0, 0))
            top = o
            bottom = c

        painter.setPen(pen)
        painter.setBrush(brush)

        painter.drawLine(QPointF(x, l), QPointF(x, h))

        height = top - bottom
        if height == 0:
            height = 0.0001

        rect = QRectF(
            x - self.candle_width / 2,
            bottom,
            self.candle_width,
            height,
        )
        painter.drawRect(rect)

    def _generate_picture(self):
        self.picture = QPicture()
        painter = QPainter(self.picture)

        for i, candle in enumerate(self.candles):
            self._draw_one_candle(painter, i, candle)

        painter.end()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()


# =========================
# Aktuelle Candle
# =========================

class CurrentCandleItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.candle: Candle | None = None
        self.x = 0
        self.picture = QPicture()
        self.candle_width = 0.7

    def set_current_candle(self, x: int, candle: Candle):
        self.prepareGeometryChange()
        self.x = x
        self.candle = candle
        self._generate_picture()
        self.update()

    def clear(self):
        self.prepareGeometryChange()
        self.candle = None
        self.picture = QPicture()
        self.update()

    def _generate_picture(self):
        self.picture = QPicture()

        if self.candle is None:
            return

        painter = QPainter(self.picture)

        o = self.candle.open
        h = self.candle.high
        l = self.candle.low
        c = self.candle.close

        if c >= o:
            pen = pg.mkPen((0, 170, 0), width=2)
            brush = pg.mkBrush((0, 170, 0))
            top = c
            bottom = o
        else:
            pen = pg.mkPen((200, 0, 0), width=2)
            brush = pg.mkBrush((200, 0, 0))
            top = o
            bottom = c

        painter.setPen(pen)
        painter.setBrush(brush)

        painter.drawLine(QPointF(self.x, l), QPointF(self.x, h))

        height = top - bottom
        if height == 0:
            height = 0.0001

        rect = QRectF(
            self.x - self.candle_width / 2,
            bottom,
            self.candle_width,
            height,
        )
        painter.drawRect(rect)

        painter.end()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()


# =========================
# Bitget WebSocket Worker
# =========================

class BitgetWsWorker(QThread):
    status_signal = Signal(str)
    error_signal = Signal(str)

    def __init__(self, trade_queue: queue.Queue):
        super().__init__()
        self.trade_queue = trade_queue
        self._running = True
        self._seen_trade_ids: set[str] = set()

    def stop(self):
        self._running = False

    def run(self):
        try:
            asyncio.run(self._run_ws())
        except Exception as exc:
            self.error_signal.emit(f"Worker crashed: {exc}")

    async def _run_ws(self):
        subscribe_msg = {
            "op": "subscribe",
            "args": [
                {
                    "instType": INST_TYPE,
                    "channel": CHANNEL,
                    "instId": SYMBOL,
                }
            ],
        }

        while self._running:
            try:
                self.status_signal.emit("Verbinde WebSocket...")

                async with websockets.connect(
                    WS_URL,
                    ping_interval=20,
                    ping_timeout=20,
                ) as ws:
                    self.status_signal.emit("WebSocket verbunden")
                    await ws.send(json.dumps(subscribe_msg))
                    self.status_signal.emit(f"Subscribed: {SYMBOL} {CHANNEL}")

                    while self._running:
                        msg = await ws.recv()
                        payload = json.loads(msg)
                        self._handle_payload(payload)

            except Exception as exc:
                self.error_signal.emit(f"WS Fehler: {exc}")
                self.status_signal.emit("Reconnect in 2s...")
                await asyncio.sleep(2)

    def _handle_payload(self, payload: dict):
        if payload.get("event") == "subscribe":
            return

        data = payload.get("data")
        if not data:
            return

        # Sicherheitshalber zeitlich sortieren
        try:
            data = sorted(data, key=lambda x: (int(x["ts"]), str(x["tradeId"])))
        except Exception:
            pass

        for item in data:
            trade_id = str(item["tradeId"])

            if trade_id in self._seen_trade_ids:
                continue

            self._seen_trade_ids.add(trade_id)

            # Set nicht unendlich wachsen lassen
            if len(self._seen_trade_ids) > 20000:
                self._seen_trade_ids = set(list(self._seen_trade_ids)[-10000:])

            trade = Trade(
                ts_ms=int(item["ts"]),
                price=float(item["price"]),
                size=float(item["size"]),
                side=str(item["side"]),
                trade_id=trade_id,
            )
            self.trade_queue.put(trade)


# =========================
# Hauptfenster
# =========================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PySide6 + pyqtgraph + Bitget Live Candles")
        self.resize(1200, 700)

        self.follow_live = True
        self.ws_status_text = "Noch nicht verbunden"

        self.trade_queue: queue.Queue[Trade] = queue.Queue()
        self.aggregator = CandleAggregator(
            interval_seconds=CANDLE_INTERVAL_SECONDS,
            max_completed=MAX_COMPLETED_CANDLES,
        )

        self._setup_ui()
        self._setup_plot()
        self._setup_timers()
        self._setup_ws_worker()

        self._update_status_label()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        root_layout.addLayout(top_bar)

        self.follow_button = QPushButton("Follow Live: ON")
        self.follow_button.clicked.connect(self.toggle_follow_live)
        top_bar.addWidget(self.follow_button)

        self.reset_view_button = QPushButton("Reset View")
        self.reset_view_button.clicked.connect(self.reset_view)
        top_bar.addWidget(self.reset_view_button)

        self.status_label = QLabel("")
        top_bar.addWidget(self.status_label)

        top_bar.addStretch()

        self.plot_widget = pg.PlotWidget()
        root_layout.addWidget(self.plot_widget)

    def _setup_plot(self):
        self.plot_widget.showGrid(x=True, y=True, alpha=0.25)
        self.plot_widget.setLabel("left", "Preis")
        self.plot_widget.setLabel("bottom", "Candle Index")
        self.plot_widget.setMouseEnabled(x=True, y=True)
        self.plot_widget.disableAutoRange()

        self.historical_item = HistoricalCandlesItem([])
        self.current_item = CurrentCandleItem()

        self.plot_widget.addItem(self.historical_item)
        self.plot_widget.addItem(self.current_item)

    def _setup_timers(self):
        # Alle 250ms: neue Trades in Candles einarbeiten und Chart aktualisieren
        self.trade_timer = QTimer()
        self.trade_timer.timeout.connect(self.process_trade_queue)
        self.trade_timer.start(UI_REFRESH_MS)

        # Nur für Status + Follow-Live
        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.periodic_ui_refresh)
        self.ui_timer.start(500)

    def _setup_ws_worker(self):
        self.ws_worker = BitgetWsWorker(self.trade_queue)
        self.ws_worker.status_signal.connect(self.on_ws_status)
        self.ws_worker.error_signal.connect(self.on_ws_error)
        self.ws_worker.start()

    def on_ws_status(self, text: str):
        self.ws_status_text = text

    def on_ws_error(self, text: str):
        self.ws_status_text = text
        print(text)

    def toggle_follow_live(self):
        self.follow_live = not self.follow_live
        self.follow_button.setText(f"Follow Live: {'ON' if self.follow_live else 'OFF'}")

        if self.follow_live:
            self.scroll_to_latest()

    def reset_view(self):
        self._set_reasonable_view()
        if self.follow_live:
            self.scroll_to_latest()

    def _set_reasonable_view(self):
        count_completed = len(self.aggregator.completed)
        has_current = self.aggregator.current is not None
        total = count_completed + (1 if has_current else 0)

        right = max(total, 10)
        left = max(0, right - 80)

        low, high = self.aggregator.get_price_range()
        pad = max((high - low) * 0.1, 0.5)

        self.plot_widget.setXRange(left, right + 2, padding=0)
        self.plot_widget.setYRange(low - pad, high + pad, padding=0)

    def scroll_to_latest(self):
        count_completed = len(self.aggregator.completed)
        has_current = self.aggregator.current is not None
        total = count_completed + (1 if has_current else 0)

        right = max(total, 10)
        left = max(0, right - 80)

        current_view = self.plot_widget.viewRange()
        y_min, y_max = current_view[1]

        self.plot_widget.setXRange(left, right + 2, padding=0)
        self.plot_widget.setYRange(y_min, y_max, padding=0)

    def process_trade_queue(self):
        """
        Alle 250ms:
        - alle bis dahin empfangenen Trades abholen
        - Aggregator updaten
        - Chart aktualisieren
        """
        got_new_data = False
        closed_any = False

        while True:
            try:
                trade = self.trade_queue.get_nowait()
            except queue.Empty:
                break

            got_new_data = True
            closed_candle = self.aggregator.update_trade(trade)

            if closed_candle is not None:
                self.historical_item.append_candle(closed_candle)
                closed_any = True

        if self.aggregator.current is not None:
            current_x = len(self.aggregator.completed)
            self.current_item.set_current_candle(current_x, self.aggregator.current)

        if got_new_data and not self.aggregator.completed:
            self.reset_view()

        if closed_any:
            self._set_reasonable_view()
            if self.follow_live:
                self.scroll_to_latest()

    def periodic_ui_refresh(self):
        self._update_status_label()

        if self.follow_live:
            self.scroll_to_latest()

    def _update_status_label(self):
        interval = self.aggregator.interval_seconds
        current = self.aggregator.current

        if current is None:
            self.status_label.setText(
                f"{self.ws_status_text} | Warte auf Trades..."
            )
            return

        next_close_ts = current.start_ts + interval
        remaining = max(0.0, next_close_ts - time.time())

        self.status_label.setText(
            f"{self.ws_status_text} | "
            f"Intervall: {interval}s | "
            f"Completed: {len(self.aggregator.completed)} | "
            f"O:{current.open:.2f} H:{current.high:.2f} "
            f"L:{current.low:.2f} C:{current.close:.2f} "
            f"V:{current.volume:.4f} | "
            f"Nächste Candle in: {remaining:.1f}s"
        )

    def closeEvent(self, event):
        if hasattr(self, "ws_worker"):
            self.ws_worker.stop()
            self.ws_worker.wait(2000)
        super().closeEvent(event)


# =========================
# Start
# =========================

if __name__ == "__main__":
    app = QApplication(sys.argv)
    pg.setConfigOptions(antialias=False)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())