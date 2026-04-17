import sys
import os
import numpy as np
from PIL import Image
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QScrollArea, QFrame, QSplitter,
    QMessageBox
)
from PyQt5.QtGui import QImage, QPixmap, QPainter, QColor, QFont, QDragEnterEvent, QDropEvent
from PyQt5.QtCore import Qt, QSize, QPoint, QMimeData, QRect
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt


class ImageLabel(QLabel):
    """自定义图像显示标签，支持鼠标跟踪和拖拽"""
    
    def __init__(self, parent=None, main_window=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setAlignment(Qt.AlignCenter)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setMinimumSize(400, 300)
        self.setStyleSheet("background-color: #f0f0f0; border: 2px dashed #999;")
        self.pixmap = None
        self.original_image = None
        self.scaled_pixmap = None
        self.scale_factor = 1.0
    
    def set_image(self, image):
        """设置图像"""
        self.original_image = image
        self.pixmap = self.pil_to_qpixmap(image)
        self.update_display()
        self.setStyleSheet("background-color: #f0f0f0; border: 2px solid #999;")
    
    def pil_to_qpixmap(self, image):
        """将PIL图像转换为QPixmap"""
        # 转换为RGB模式
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        # 获取图像数据
        data = np.array(image)
        
        # RGB格式在Qt中需要转换为BGR
        data = data[:, :, ::-1].copy()
        
        # 创建QImage
        qim = QImage(
            data.data, 
            data.shape[1], 
            data.shape[0], 
            data.shape[1] * 3, 
            QImage.Format_RGB888
        )
        
        return QPixmap.fromImage(qim)
    
    def update_display(self):
        """更新显示"""
        if self.pixmap is None:
            self.clear()
            return
        
        # 计算缩放比例，保持图像比例
        label_size = self.size()
        pixmap_size = self.pixmap.size()
        
        scale_x = label_size.width() / pixmap_size.width()
        scale_y = label_size.height() / pixmap_size.height()
        self.scale_factor = min(scale_x, scale_y)
        
        # 限制最小缩放比例
        if self.scale_factor > 1.0:
            self.scale_factor = 1.0
        
        scaled_size = pixmap_size * self.scale_factor
        self.scaled_pixmap = self.pixmap.scaled(
            scaled_size, 
            Qt.KeepAspectRatio, 
            Qt.SmoothTransformation
        )
        self.setPixmap(self.scaled_pixmap)
    
    def resizeEvent(self, event):
        """窗口大小改变时重新缩放图像"""
        super().resizeEvent(event)
        self.update_display()
    
    def get_image_pos(self, mouse_pos):
        """将鼠标位置转换为图像坐标"""
        if self.scaled_pixmap is None:
            return None
        
        # 计算图像在标签中的位置
        label_size = self.size()
        pixmap_size = self.scaled_pixmap.size()
        
        x_offset = (label_size.width() - pixmap_size.width()) // 2
        y_offset = (label_size.height() - pixmap_size.height()) // 2
        
        # 检查鼠标是否在图像范围内
        if (mouse_pos.x() < x_offset or 
            mouse_pos.x() >= x_offset + pixmap_size.width() or
            mouse_pos.y() < y_offset or 
            mouse_pos.y() >= y_offset + pixmap_size.height()):
            return None
        
        # 计算在原始图像中的坐标
        image_x = int((mouse_pos.x() - x_offset) / self.scale_factor)
        image_y = int((mouse_pos.y() - y_offset) / self.scale_factor)
        
        return QPoint(image_x, image_y)
    
    def mouseMoveEvent(self, event):
        """鼠标移动事件"""
        if self.original_image is None or self.main_window is None:
            return
        
        image_pos = self.get_image_pos(event.pos())
        if image_pos is None:
            # 鼠标不在图像范围内
            self.main_window.hide_pixel_info()
        else:
            # 获取像素值
            try:
                pixel = self.original_image.getpixel((image_pos.x(), image_pos.y()))
                self.main_window.show_pixel_info(
                    image_pos.x(), 
                    image_pos.y(), 
                    pixel
                )
            except Exception as e:
                pass
    
    def leaveEvent(self, event):
        """鼠标离开事件"""
        if self.main_window is not None:
            self.main_window.hide_pixel_info()
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)
    
    def dropEvent(self, event: QDropEvent):
        """放下事件"""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                file_path = urls[0].toLocalFile()
                if self.is_valid_image(file_path) and self.main_window is not None:
                    self.main_window.load_image(file_path)
                    event.acceptProposedAction()
                else:
                    QMessageBox.warning(self, "错误", f"不支持的文件格式: {os.path.basename(file_path)}")
    
    def is_valid_image(self, file_path):
        """检查是否为有效图像文件"""
        valid_extensions = ['.png', '.jpg', '.jpeg', '.bmp', '.gif']
        ext = os.path.splitext(file_path)[1].lower()
        return ext in valid_extensions


class HistogramCanvas(FigureCanvas):
    """直方图显示画布"""
    
    def __init__(self, parent=None, title=""):
        self.fig = Figure(figsize=(4, 2.5), dpi=80)
        self.axes = self.fig.add_subplot(111)
        self.title = title
        super().__init__(self.fig)
        self.fig.set_facecolor('#f0f0f0')
        self.axes.set_facecolor('#f0f0f0')
        self.fig.tight_layout()
        # 设置最小尺寸
        self.setMinimumSize(300, 200)
    
    def plot_histogram(self, data, color='gray'):
        """绘制直方图"""
        self.axes.clear()
        
        # 绘制直方图
        self.axes.hist(data, bins=256, range=(0, 256), color=color, alpha=0.7)
        
        # 设置标题和标签
        self.axes.set_title(self.title, fontsize=12, fontweight='bold')
        self.axes.set_xlabel('像素值', fontsize=10)
        self.axes.set_ylabel('频数', fontsize=10)
        self.axes.set_xlim(0, 255)
        
        # 设置刻度标签大小
        self.axes.tick_params(axis='both', which='major', labelsize=8)
        
        # 设置网格
        self.axes.grid(True, alpha=0.3)
        
        # 重新绘制
        self.draw()


class ImageAnalyzer(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("图像分析工具")
        self.setMinimumSize(1200, 800)
        
        # 初始化UI
        self.init_ui()
        
        # 初始化图像数据
        self.original_image = None
        self.image_array = None
    
    def init_ui(self):
        """初始化UI"""
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 创建主布局
        main_layout = QHBoxLayout(central_widget)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 创建左侧图像显示区域
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        # 顶部控制按钮
        control_layout = QHBoxLayout()
        
        self.open_button = QPushButton("打开图像")
        self.open_button.clicked.connect(self.open_image_dialog)
        self.open_button.setMinimumHeight(40)
        self.open_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 14px;
                border-radius: 5px;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        control_layout.addWidget(self.open_button)
        
        self.drag_label = QLabel("或拖拽图像到下方区域")
        self.drag_label.setAlignment(Qt.AlignCenter)
        self.drag_label.setStyleSheet("font-size: 14px; color: #666;")
        control_layout.addWidget(self.drag_label)
        
        left_layout.addLayout(control_layout)
        
        # 图像显示区域
        self.image_label = ImageLabel(self, main_window=self)
        
        # 添加滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.image_label)
        scroll_area.setMinimumSize(400, 300)
        left_layout.addWidget(scroll_area)
        
        splitter.addWidget(left_widget)
        
        # 创建右侧信息面板
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_widget.setMinimumWidth(380)
        
        # 像素信息显示区域
        pixel_info_frame = QFrame()
        pixel_info_frame.setFrameStyle(QFrame.StyledPanel)
        pixel_info_frame.setStyleSheet("QFrame { background-color: #ffffff; border-radius: 5px; padding: 10px; }")
        pixel_info_layout = QVBoxLayout(pixel_info_frame)
        
        pixel_title = QLabel("鼠标位置信息")
        pixel_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #333; margin-bottom: 8px;")
        pixel_info_layout.addWidget(pixel_title)
        
        # 坐标信息
        coord_layout = QHBoxLayout()
        coord_label = QLabel("坐标:")
        coord_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.coord_value = QLabel("X: -, Y: -")
        self.coord_value.setStyleSheet("font-size: 14px; color: #555;")
        coord_layout.addWidget(coord_label)
        coord_layout.addWidget(self.coord_value)
        coord_layout.addStretch()
        pixel_info_layout.addLayout(coord_layout)
        
        # RGB信息
        rgb_title = QLabel("像素值 (R, G, B):")
        rgb_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 8px;")
        pixel_info_layout.addWidget(rgb_title)
        
        # 通道颜色显示
        channels_layout = QVBoxLayout()
        
        # R通道
        r_layout = QHBoxLayout()
        r_label = QLabel("R:")
        r_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #f44336;")
        self.r_value = QLabel("-")
        self.r_value.setStyleSheet("font-size: 14px; color: #555;")
        r_layout.addWidget(r_label)
        r_layout.addWidget(self.r_value)
        r_layout.addStretch()
        channels_layout.addLayout(r_layout)
        
        # G通道
        g_layout = QHBoxLayout()
        g_label = QLabel("G:")
        g_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #4CAF50;")
        self.g_value = QLabel("-")
        self.g_value.setStyleSheet("font-size: 14px; color: #555;")
        g_layout.addWidget(g_label)
        g_layout.addWidget(self.g_value)
        g_layout.addStretch()
        channels_layout.addLayout(g_layout)
        
        # B通道
        b_layout = QHBoxLayout()
        b_label = QLabel("B:")
        b_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #2196F3;")
        self.b_value = QLabel("-")
        self.b_value.setStyleSheet("font-size: 14px; color: #555;")
        b_layout.addWidget(b_label)
        b_layout.addWidget(self.b_value)
        b_layout.addStretch()
        channels_layout.addLayout(b_layout)
        
        pixel_info_layout.addLayout(channels_layout)
        
        right_layout.addWidget(pixel_info_frame)
        
        # 统计信息显示区域
        stats_frame = QFrame()
        stats_frame.setFrameStyle(QFrame.StyledPanel)
        stats_frame.setStyleSheet("QFrame { background-color: #ffffff; border-radius: 5px; padding: 10px; margin-top: 10px; }")
        stats_layout = QVBoxLayout(stats_frame)
        
        stats_title = QLabel("图像统计信息")
        stats_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #333; margin-bottom: 8px;")
        stats_layout.addWidget(stats_title)
        
        # 图像尺寸
        size_layout = QHBoxLayout()
        size_label = QLabel("图像尺寸:")
        size_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.size_value = QLabel("宽度: -, 高度: -")
        self.size_value.setStyleSheet("font-size: 14px; color: #555;")
        size_layout.addWidget(size_label)
        size_layout.addWidget(self.size_value)
        size_layout.addStretch()
        stats_layout.addLayout(size_layout)
        
        # 均值信息
        mean_title = QLabel("通道均值:")
        mean_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 8px;")
        stats_layout.addWidget(mean_title)
        
        mean_layout = QVBoxLayout()
        
        # R均值
        r_mean_layout = QHBoxLayout()
        r_mean_label = QLabel("R均值:")
        r_mean_label.setStyleSheet("font-size: 14px; color: #f44336;")
        self.r_mean_value = QLabel("-")
        self.r_mean_value.setStyleSheet("font-size: 14px; color: #555;")
        r_mean_layout.addWidget(r_mean_label)
        r_mean_layout.addWidget(self.r_mean_value)
        r_mean_layout.addStretch()
        mean_layout.addLayout(r_mean_layout)
        
        # G均值
        g_mean_layout = QHBoxLayout()
        g_mean_label = QLabel("G均值:")
        g_mean_label.setStyleSheet("font-size: 14px; color: #4CAF50;")
        self.g_mean_value = QLabel("-")
        self.g_mean_value.setStyleSheet("font-size: 14px; color: #555;")
        g_mean_layout.addWidget(g_mean_label)
        g_mean_layout.addWidget(self.g_mean_value)
        g_mean_layout.addStretch()
        mean_layout.addLayout(g_mean_layout)
        
        # B均值
        b_mean_layout = QHBoxLayout()
        b_mean_label = QLabel("B均值:")
        b_mean_label.setStyleSheet("font-size: 14px; color: #2196F3;")
        self.b_mean_value = QLabel("-")
        self.b_mean_value.setStyleSheet("font-size: 14px; color: #555;")
        b_mean_layout.addWidget(b_mean_label)
        b_mean_layout.addWidget(self.b_mean_value)
        b_mean_layout.addStretch()
        mean_layout.addLayout(b_mean_layout)
        
        stats_layout.addLayout(mean_layout)
        
        # 中位数信息
        median_title = QLabel("通道中位数:")
        median_title.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 8px;")
        stats_layout.addWidget(median_title)
        
        median_layout = QVBoxLayout()
        
        # R中位数
        r_median_layout = QHBoxLayout()
        r_median_label = QLabel("R中位数:")
        r_median_label.setStyleSheet("font-size: 14px; color: #f44336;")
        self.r_median_value = QLabel("-")
        self.r_median_value.setStyleSheet("font-size: 14px; color: #555;")
        r_median_layout.addWidget(r_median_label)
        r_median_layout.addWidget(self.r_median_value)
        r_median_layout.addStretch()
        median_layout.addLayout(r_median_layout)
        
        # G中位数
        g_median_layout = QHBoxLayout()
        g_median_label = QLabel("G中位数:")
        g_median_label.setStyleSheet("font-size: 14px; color: #4CAF50;")
        self.g_median_value = QLabel("-")
        self.g_median_value.setStyleSheet("font-size: 14px; color: #555;")
        g_median_layout.addWidget(g_median_label)
        g_median_layout.addWidget(self.g_median_value)
        g_median_layout.addStretch()
        median_layout.addLayout(g_median_layout)
        
        # B中位数
        b_median_layout = QHBoxLayout()
        b_median_label = QLabel("B中位数:")
        b_median_label.setStyleSheet("font-size: 14px; color: #2196F3;")
        self.b_median_value = QLabel("-")
        self.b_median_value.setStyleSheet("font-size: 14px; color: #555;")
        b_median_layout.addWidget(b_median_label)
        b_median_layout.addWidget(self.b_median_value)
        b_median_layout.addStretch()
        median_layout.addLayout(b_median_layout)
        
        stats_layout.addLayout(median_layout)
        
        right_layout.addWidget(stats_frame)
        
        # 直方图显示区域
        hist_frame = QFrame()
        hist_frame.setFrameStyle(QFrame.StyledPanel)
        hist_frame.setStyleSheet("QFrame { background-color: #ffffff; border-radius: 5px; padding: 10px; margin-top: 10px; }")
        hist_layout = QVBoxLayout(hist_frame)
        
        hist_title = QLabel("三通道直方图")
        hist_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #333; margin-bottom: 8px;")
        hist_layout.addWidget(hist_title)
        
        # 创建三个直方图画布
        self.r_hist = HistogramCanvas(title="R通道直方图")
        self.g_hist = HistogramCanvas(title="G通道直方图")
        self.b_hist = HistogramCanvas(title="B通道直方图")
        
        hist_layout.addWidget(self.r_hist)
        hist_layout.addWidget(self.g_hist)
        hist_layout.addWidget(self.b_hist)
        
        right_layout.addWidget(hist_frame)
        
        # 添加弹性空间
        right_layout.addStretch()
        
        # 给右侧面板添加滚动区域
        right_scroll_area = QScrollArea()
        right_scroll_area.setWidgetResizable(True)
        right_scroll_area.setWidget(right_widget)
        right_scroll_area.setMinimumWidth(400)
        
        splitter.addWidget(right_scroll_area)
        
        # 设置分割器比例
        splitter.setSizes([800, 400])
        
        main_layout.addWidget(splitter)
    
    def open_image_dialog(self):
        """打开文件对话框选择图像"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择图像",
            "",
            "图像文件 (*.png *.jpg *.jpeg *.bmp *.gif);;所有文件 (*)"
        )
        
        if file_path:
            self.load_image(file_path)
    
    def load_image(self, file_path):
        """加载图像"""
        try:
            # 打开图像
            image = Image.open(file_path)
            
            # 转换为RGB模式
            if image.mode != "RGB":
                image = image.convert("RGB")
            
            # 保存原始图像
            self.original_image = image
            self.image_label.set_image(image)
            
            # 转换为numpy数组用于统计
            self.image_array = np.array(image)
            
            # 更新统计信息
            self.update_statistics()
            
            # 更新直方图
            self.update_histograms()
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法加载图像: {str(e)}")
    
    def update_statistics(self):
        """更新统计信息"""
        if self.image_array is None:
            return
        
        # 获取图像尺寸
        height, width = self.image_array.shape[:2]
        self.size_value.setText(f"宽度: {width}, 高度: {height}")
        
        # 计算各通道的均值
        r_mean = np.mean(self.image_array[:, :, 0])
        g_mean = np.mean(self.image_array[:, :, 1])
        b_mean = np.mean(self.image_array[:, :, 2])
        
        self.r_mean_value.setText(f"{r_mean:.2f}")
        self.g_mean_value.setText(f"{g_mean:.2f}")
        self.b_mean_value.setText(f"{b_mean:.2f}")
        
        # 计算各通道的中位数
        r_median = np.median(self.image_array[:, :, 0])
        g_median = np.median(self.image_array[:, :, 1])
        b_median = np.median(self.image_array[:, :, 2])
        
        self.r_median_value.setText(f"{r_median:.2f}")
        self.g_median_value.setText(f"{g_median:.2f}")
        self.b_median_value.setText(f"{b_median:.2f}")
    
    def update_histograms(self):
        """更新直方图"""
        if self.image_array is None:
            return
        
        # 提取各通道数据
        r_channel = self.image_array[:, :, 0].flatten()
        g_channel = self.image_array[:, :, 1].flatten()
        b_channel = self.image_array[:, :, 2].flatten()
        
        # 绘制直方图
        self.r_hist.plot_histogram(r_channel, color='#f44336')
        self.g_hist.plot_histogram(g_channel, color='#4CAF50')
        self.b_hist.plot_histogram(b_channel, color='#2196F3')
    
    def show_pixel_info(self, x, y, pixel):
        """显示像素信息"""
        # 更新坐标
        self.coord_value.setText(f"X: {x}, Y: {y}")
        
        # 更新RGB值
        if len(pixel) >= 3:
            self.r_value.setText(str(pixel[0]))
            self.g_value.setText(str(pixel[1]))
            self.b_value.setText(str(pixel[2]))
        else:
            # 灰度图像
            self.r_value.setText(str(pixel))
            self.g_value.setText(str(pixel))
            self.b_value.setText(str(pixel))
    
    def hide_pixel_info(self):
        """隐藏像素信息"""
        self.coord_value.setText("X: -, Y: -")
        self.r_value.setText("-")
        self.g_value.setText("-")
        self.b_value.setText("-")


def main():
    """主函数"""
    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle('Fusion')
    
    # 创建主窗口
    window = ImageAnalyzer()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
