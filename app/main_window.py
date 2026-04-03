import sys
import random
from PySide6.QtWidgets import QMainWindow, QApplication, QLabel, QWidget, QGridLayout
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer
from PySide6.QtGui import QPicture, QPainter
import pyqtgraph as pg


def generate_random_candles(count=30, start_price=100):
    candles = []
    current_price = start_price

    for _ in range(count):
        o = current_price
        c = o + random.uniform(-3, 3)
        h = max(o, c) + random.uniform(0, 2)
        l = min(o, c) - random.uniform(0, 2)
        candles.append((o, h, l, c))
        current_price = c

    return candles

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TTerminal")

        container = QWidget()
        self.setCentralWidget(container)

        layout = QGridLayout(container)

        # Widget -1-
        label1 = QLabel("This is the frist Version of the terminal")
        label1.setAlignment(Qt.AlignCenter)
        layout.addWidget(label1, 0, 0)

        # Widget -2-
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.showGrid(x=True, y=True)
        self.plot_widget.setLabel("right", "Price")
        self.plot_widget.setLabel("bottom", "Time")

        self.historical_candles = generate_random_candles(count=100, start_price=100)

        self.historical_item = HistoricalCandleItem(self.historical_candles)
        self.plot_widget.addItem(self.historical_item)

        last_index = len(self.historical_candles) - 1
        last_close = self.historical_candles[-1][3]

        self.current_x = last_index + 1
        self.current_item = CurrentCandleItem(
            x=self.current_x,
            open_price=last_close,
            high_price=last_close,
            low_price=last_close,
            close_price=last_close
        )
        self.plot_widget.addItem(self.current_item)

        self.plot_widget.setXRange(-1, self.current_x + 3)
        self.plot_widget.enableAutoRange(axis="y")

        self.timer = QTimer()
        self.timer.timeout.connect(self._update_live_price_example)
        self.timer.start(250)

        self.candle_timer = QTimer()
        self.candle_timer.timeout.connect(self._close_current_candle_and_start_new)
        self.candle_timer.start(5000)

        layout.addWidget(self.plot_widget, 1, 0)

    def _update_live_price_example(self):
        current_close = self.current_item.close_price
        new_price = current_close + random.uniform(-1.0, 1.0)
        self.current_item.update_candle(new_price)

    def _close_current_candle_and_start_new(self):
        finished_candle = self.current_item.get_ohlc()
        self.historical_candles.append(finished_candle)

        self.historical_item.update_candles(self.historical_candles)

        last_close = finished_candle[3]

        self.plot_widget.removeItem(self.current_item)

        self.current_x = len(self.historical_candles)
        self.current_item = CurrentCandleItem(
            x=self.current_x,
            open_price=last_close,
            high_price=last_close,
            low_price=last_close,
            close_price=last_close
        )
        self.plot_widget.addItem(self.current_item)

class HistoricalCandleItem(pg.GraphicsObject):
    def __init__(self, candles):
        super().__init__()

        self.candles = candles

        self.picture = QPicture()
        self.candle_width = 0.8

        self._generate_picture()

    def _generate_picture(self):
        painter = QPainter(self.picture)

        for x, (o, h, l, c) in enumerate(self.candles):
            if c >= o:
                pen = pg.mkPen("g", width=1)
                brush = pg.mkBrush("g")
                top = c
                bottom = o

            else:
                pen = pg.mkPen("r", width=1)
                brush = pg.mkBrush("r")
                top = o
                bottom = c

            painter.setPen(pen)
            painter.setBrush(brush)

            painter.drawLine(QPointF(x, l), QPointF(x, h))

            height = top - bottom
            if abs(height) < 0.0001:
                height = 0.001

            rect_candle_body = QRectF(
                x - self.candle_width / 2,
                bottom,
                self.candle_width,
                height
            )
            painter.drawRect(rect_candle_body)

        painter.end()

    def update_candles(self, candles):
        self.prepareGeometryChange()
        self.candles = candles
        self._generate_picture()
        self.update()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()

class CurrentCandleItem(pg.GraphicsObject):
    def __init__(self, x, open_price, high_price, low_price, close_price):
        super().__init__()

        self.x = x
        self.open_price = open_price
        self.high_price = high_price
        self.low_price = low_price
        self.close_price = close_price

        self.candle_width = 0.6
        self.picture = QPicture()

        self._generate_picture()

    def _generate_picture(self):
        self.picture = QPicture()
        painter = QPainter(self.picture)

        o = self.open_price
        h = self.high_price
        l = self.low_price
        c = self.close_price
        x = self.x

        if c >= o:
            pen = pg.mkPen("g", width=1)
            brush = pg.mkBrush("g")
            top = c
            bottom = o
        else:
            pen = pg.mkPen("r", width=1)
            brush = pg.mkBrush("r")
            top = o
            bottom = c

        painter.setPen(pen)
        painter.setBrush(brush)

        painter.drawLine(QPointF(x, l), QPointF(x, h))

        height = top - bottom
        if height == 0:
            height = 0.001

        rect = QRectF(
            x - self.candle_width / 2,
            bottom,
            self.candle_width,
            height
        )
        painter.drawRect(rect)

        painter.end()

    def update_candle(self, new_price):
        self.prepareGeometryChange()

        self.close_price = new_price
        self.high_price = max(self.high_price, new_price)
        self.low_price = min(self.low_price, new_price)

        self._generate_picture()
        self.update()

    def get_ohlc(self):
        return (
            self.open_price,
            self.high_price,
            self.low_price,
            self.close_price
        )

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()


if __name__ == "__main__":
    app = QApplication()

    pg.setConfigOptions(antialias=False)

    window = MainWindow()
    window.resize(1000,600)
    window.show()

    sys.exit(app.exec())