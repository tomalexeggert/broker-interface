import sys
import time
import random
from PySide6.QtGui import QPicture, QPainter
from PySide6.QtCore import QTimer, QRectF, QPointF
from PySide6.QtWidgets import QApplication, QMainWindow
import pyqtgraph as pg
from dataclasses import dataclass

@dataclass
class Candle:
    start_ts: int
    open: float
    high: float
    low: float
    close: float


class CandlestickItem(pg.GraphicsObject):
    def __init__(self, candles=None):
        super().__init__()
        self.candles = candles or []
        self.picture = QPicture()
        self.generate_picture()

    def set_data(self, candles):
        self.candles = candles
        self.generate_picture()
        self.prepareGeometryChange()
        self.update()

    def generate_picture(self):
        self.picture = QPicture()
        painter = QPainter(self.picture)
        candle_width = 0.6

        for i, candle in enumerate(self.candles):
            x = i
            o = candle.open
            h = candle.high
            l = candle.low
            c = candle.close

            if c >= o:
                painter.setPen(pg.mkPen("g"))
                painter.setBrush(pg.mkBrush("g"))
                top = c
                bottom = o
            else:
                painter.setPen(pg.mkPen("r"))
                painter.setBrush(pg.mkBrush("r"))
                top = o
                bottom = c

            painter.drawLine(QPointF(x, l), QPointF(x, h))

            height = top - bottom
            if height == 0:
                height = 0.0001

            rect = QRectF(x - candle_width / 2, bottom, candle_width, height)
            painter.drawRect(rect)

        painter.end()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()


def get_bucket_start(timestamp_s: float, interval_s: int) -> int:
    return int(timestamp_s // interval_s) * interval_s


class CandleAggregator:
    def __init__(self, interval_seconds=5):
        self.interval_seconds = interval_seconds
        self.completed = []
        self.current = None

    def update_tick(self, timestamp_s: float, price: float):
        bucket = get_bucket_start(timestamp_s, self.interval_seconds)

        if self.current is None:
            self.current = Candle(bucket, price, price, price, price)
            return

        if bucket == self.current.start_ts:
            self.current.high = max(self.current.high, price)
            self.current.low = min(self.current.low, price)
            self.current.close = price
        else:
            self.completed.append(self.current)
            self.current = Candle(bucket, price, price, price, price)

    def get_all_candles(self):
        return self.completed + ([self.current] if self.current else [])
    
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live Candlestick Demo")
        self.resize(1000, 600)

        self.plot_widget = pg.PlotWidget()
        self.setCentralWidget(self.plot_widget)
        self.plot_widget.showGrid(x=True, y=True)

        self.aggregator = CandleAggregator(interval_seconds=5)
        self.candle_item = CandlestickItem([])
        self.plot_widget.addItem(self.candle_item)

        self.last_price = 100.0

        # simulierte Tickdaten: alle 100 ms
        self.tick_timer = QTimer()
        self.tick_timer.timeout.connect(self.generate_tick)
        self.tick_timer.start(100)

        # Chart-Refresh: alle 500 ms
        self.redraw_timer = QTimer()
        self.redraw_timer.timeout.connect(self.refresh_chart)
        self.redraw_timer.start(500)

    def generate_tick(self):
        self.last_price += random.uniform(-0.3, 0.3)
        ts = time.time()
        self.aggregator.update_tick(ts, self.last_price)

    def refresh_chart(self):
        candles = self.aggregator.get_all_candles()
        self.candle_item.set_data(candles)
        self.plot_widget.enableAutoRange()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())