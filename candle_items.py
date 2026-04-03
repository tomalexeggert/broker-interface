from dataclasses import dataclass

from PySide6.QtCore import QRectF, QPointF
from PySide6.QtGui import QPainter, QPicture

import pyqtgraph as pg

@dataclass
class Candle:
    start_ts: int
    open: float
    high: float
    low: float
    close: float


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

        # Docht
        painter.drawLine(QPointF(x, l), QPointF(x, h))

        # Body
        height = top - bottom
        if height == 0:
            height = 0.0001

        rect = QRectF(
            x - self.candle_width / 2,
            bottom,
            self.candle_width,
            height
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

        # Docht
        painter.drawLine(QPointF(self.x, l), QPointF(self.x, h))

        # Body
        height = top - bottom
        if height == 0:
            height = 0.0001

        rect = QRectF(
            self.x - self.candle_width / 2,
            bottom,
            self.candle_width,
            height
        )
        painter.drawRect(rect)

        painter.end()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()