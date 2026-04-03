import sys
from PySide6.QtWidgets import QApplication, QMainWindow
import pyqtgraph as pg
from PySide6.QtGui import QPicture, QPainter, QColor
from PySide6.QtCore import QRectF


class CandlestickItem(pg.GraphicsObject):
    def __init__(self, data):
        """
        data: Liste von Tupeln im Format
        (x, open, high, low, close)
        """
        super().__init__()
        self.data = data
        self.picture = QPicture()
        self.generate_picture()

    def generate_picture(self):
        self.picture = QPicture()
        painter = QPainter(self.picture)

        candle_width = 0.6

        for x, open_, high, low, close in self.data:
            # Farbe je nach Richtung
            if close >= open_:
                painter.setPen(pg.mkPen("g"))
                painter.setBrush(pg.mkBrush("g"))
                top = close
                bottom = open_
            else:
                painter.setPen(pg.mkPen("r"))
                painter.setBrush(pg.mkBrush("r"))
                top = open_
                bottom = close

            # Docht
            painter.drawLine(pg.QtCore.QPointF(x, low), pg.QtCore.QPointF(x, high))

            # Kerzenkörper
            rect = QRectF(x - candle_width / 2, bottom, candle_width, top - bottom)

            # Falls open == close, damit trotzdem etwas sichtbar ist
            if top == bottom:
                rect = QRectF(x - candle_width / 2, bottom - 0.001, candle_width, 0.002)

            painter.drawRect(rect)

        painter.end()

    def paint(self, painter, option, widget):
        painter.drawPicture(0, 0, self.picture)

    def boundingRect(self):
        return self.picture.boundingRect()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Candlestick Chart mit pyqtgraph")
        self.resize(1000, 600)

        plot_widget = pg.PlotWidget()
        self.setCentralWidget(plot_widget)

        plot_widget.showGrid(x=True, y=True)
        plot_widget.setLabel("left", "Preis")
        plot_widget.setLabel("bottom", "Kerze")

        # Beispiel-Daten: (x, open, high, low, close)
        candles = [
            (0, 100, 105, 98, 103),
            (1, 103, 107, 101, 106),
            (2, 106, 108, 102, 104),
            (3, 104, 110, 103, 109),
            (4, 109, 112, 107, 108),
            (5, 108, 111, 105, 106),
            (6, 106, 109, 104, 107),
        ]

        item = CandlestickItem(candles)
        plot_widget.addItem(item)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())