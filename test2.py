import sys
import time
import random

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import pyqtgraph as pg

from candle_items import HistoricalCandlesItem, CurrentCandleItem, Candle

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

    def update_tick(self, timestamp_s: float, price: float) -> Candle | None:
        """
        Verarbeitet einen Tick.
        Gibt eine abgeschlossene Candle zurück, wenn gerade ein Intervallwechsel passiert ist.
        Sonst None.
        """
        bucket = self._get_bucket_start(timestamp_s)

        if self.current is None:
            self.current = Candle(
                start_ts=bucket,
                open=price,
                high=price,
                low=price,
                close=price,
            )
            return None

        if bucket == self.current.start_ts:
            self.current.high = max(self.current.high, price)
            self.current.low = min(self.current.low, price)
            self.current.close = price
            return None

        # Alte Candle abschließen
        closed = self.current
        self.completed.append(closed)

        # Maximalzahl begrenzen
        if len(self.completed) > self.max_completed:
            self.completed = self.completed[-self.max_completed:]

        # Neue Candle starten
        self.current = Candle(
            start_ts=bucket,
            open=price,
            high=price,
            low=price,
            close=price,
        )

        return closed

    def get_price_range(self) -> tuple[float, float]:
        """
        Für eine sinnvolle Y-Achse.
        """
        candles = self.completed[:]
        if self.current is not None:
            candles.append(self.current)

        if not candles:
            return 0.0, 1.0

        low = min(c.low for c in candles)
        high = max(c.high for c in candles)

        if low == high:
            low -= 1
            high += 1

        return low, high


# =========================
# Hauptfenster
# =========================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PySide6 + pyqtgraph Live Candles")
        self.resize(1200, 700)

        self.follow_live = True
        self.last_price = 100.0

        self.aggregator = CandleAggregator(interval_seconds=5, max_completed=300)

        self._setup_ui()
        self._setup_plot()
        self._setup_timers()

        self._seed_initial_data()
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

        # WICHTIG: kein ständiges Auto-Range
        self.plot_widget.disableAutoRange()

        # Items
        self.historical_item = HistoricalCandlesItem([])
        self.current_item = CurrentCandleItem()

        self.plot_widget.addItem(self.historical_item)
        self.plot_widget.addItem(self.current_item)

    def _setup_timers(self):
        # Tick-Simulation: alle 100 ms
        self.tick_timer = QTimer()
        self.tick_timer.timeout.connect(self.generate_tick)
        self.tick_timer.start(100)

        # Nur Status/Ansicht sanft aktualisieren
        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.periodic_ui_refresh)
        self.ui_timer.start(500)

    def _seed_initial_data(self):
        """
        Erzeugt etwas Historie, damit der Chart nicht leer startet.
        """
        now = time.time()

        # ca. 80 historische Candles simulieren
        start_time = now - 80 * self.aggregator.interval_seconds

        price = self.last_price

        for step in range(80 * 8):
            ts = start_time + step * 0.625
            price += random.uniform(-0.35, 0.35)
            self.aggregator.update_tick(ts, price)

        self.last_price = price

        self.historical_item.set_candles(self.aggregator.completed[:])

        if self.aggregator.current is not None:
            self.current_item.set_current_candle(
                len(self.aggregator.completed),
                self.aggregator.current,
            )

        self.reset_view()

    def toggle_follow_live(self):
        self.follow_live = not self.follow_live
        self.follow_button.setText(
            f"Follow Live: {'ON' if self.follow_live else 'OFF'}"
        )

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

    def periodic_ui_refresh(self):
        """
        Kein kompletter Replot.
        Nur Status pflegen und optional Follow-Live.
        """
        self._update_status_label()

        if self.follow_live:
            self.scroll_to_latest()

    def _update_status_label(self):
        interval = self.aggregator.interval_seconds
        current = self.aggregator.current

        if current is None:
            self.status_label.setText("Warte auf Daten...")
            return

        next_close_ts = current.start_ts + interval
        remaining = max(0.0, next_close_ts - time.monotonic())

        self.status_label.setText(
            f"Intervall: {interval}s | "
            f"Completed: {len(self.aggregator.completed)} | "
            f"Aktuelle Candle O:{current.open:.2f} H:{current.high:.2f} "
            f"L:{current.low:.2f} C:{current.close:.2f} | "
            f"Nächste Candle in: {remaining:.1f}s"
        )

    def generate_tick(self):
        """
        Simuliert Live-Ticks.
        Später ersetzt du das durch Bitget/WebSocket-Daten.
        """
        # kleine zufällige Bewegung
        drift = random.uniform(-0.28, 0.28)
        self.last_price += drift

        # negativer Preis wäre Quatsch
        self.last_price = max(1.0, self.last_price)

        ts = time.monotonic()
        closed_candle = self.aggregator.update_tick(ts, self.last_price)

        # Falls eine Candle gerade abgeschlossen wurde:
        if closed_candle is not None:
            self.current_item.clear()
            self.historical_item.append_candle(closed_candle)

        # Nur die aktuelle Candle neu zeichnen
        if self.aggregator.current is not None:
            current_x = len(self.aggregator.completed)
            self.current_item.set_current_candle(current_x, self.aggregator.current)


# =========================
# Start
# =========================

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # pyqtgraph Grundkonfiguration
    pg.setConfigOptions(antialias=False)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())