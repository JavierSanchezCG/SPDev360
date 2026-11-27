"""In-app environment turntable and capture tool for Substance 3D Painter."""

import ctypes
import ctypes.wintypes
import os

from PySide6 import QtCore, QtGui, QtWidgets
import _substance_painter.display as _painter_display
import substance_painter.display
import substance_painter.resource
import substance_painter.ui


STEPS = 72
STEP_DEGREES = 5
DEFAULT_OUTPUT = r"D:\PRISM2\AlienFaceHugger -GAFFER\AlienFaceHugger\02_Look_dev\enviroment\substance\output\door"
ROTATION_X_MIN = 0.810
ROTATION_X_MAX = 0.970
ROTATION_Y = 0.475
ALIGNMENT_X = 0.923
ALIGNMENT_Y = 0.507
WORLD_ITEM_Y = 0.529
VK_ESCAPE = 0x1B
_user32 = ctypes.windll.user32
_WIDGET = None


class EnvironmentTurntable(QtWidgets.QWidget):
    """Docked UI that runs Y then X and saves viewport-only PNG frames."""

    def __init__(self):
        super().__init__()
        self.setObjectName("EnvTiltXWidget")
        self.setWindowTitle("Giro Y + X y capturas")
        self.setMinimumWidth(315)
        self._base_environment = substance_painter.display.get_environment_resource()
        self._loaded = {}
        self._map_dir = os.path.join(os.path.dirname(__file__), "EnvTiltX_maps")
        self._running = False
        self._phase = "Y"
        self._step = 0
        self._remaining = 0
        self._output_folder = ""

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        heading = QtWidgets.QLabel("Secuencia de entorno · Y y X")
        heading.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(heading)
        note = QtWidgets.QLabel(
            "72 giros en Y y después 72 inclinaciones X.\n"
            "La cámara queda fija; cada paso espera antes de guardar."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        self.angle_label = QtWidgets.QLabel("Inclinación X: 0°")
        self.angle_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.angle_label)

        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(0, STEPS - 1)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(6)
        self.slider.setTickInterval(6)
        self.slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.slider.valueChanged.connect(self._on_value_changed)
        layout.addWidget(self.slider)

        slider_ends = QtWidgets.QHBoxLayout()
        slider_ends.addWidget(QtWidgets.QLabel("0°"))
        slider_ends.addStretch(1)
        slider_ends.addWidget(QtWidgets.QLabel("355°"))
        layout.addLayout(slider_ends)

        path_row = QtWidgets.QHBoxLayout()
        self.path_edit = QtWidgets.QLineEdit(DEFAULT_OUTPUT)
        self.path_edit.setToolTip("Carpeta base; se crearán eje_Y y eje_X dentro.")
        path_row.addWidget(self.path_edit, 1)
        self.browse_button = QtWidgets.QPushButton("Elegir…")
        self.browse_button.clicked.connect(self._choose_folder)
        path_row.addWidget(self.browse_button)
        layout.addLayout(path_row)

        wait_row = QtWidgets.QHBoxLayout()
        wait_row.addWidget(QtWidgets.QLabel("Espera entre pasos:"))
        self.wait_spin = QtWidgets.QSpinBox()
        self.wait_spin.setRange(1, 120)
        self.wait_spin.setValue(6)
        self.wait_spin.setSuffix(" s")
        wait_row.addWidget(self.wait_spin)
        wait_row.addStretch(1)
        layout.addLayout(wait_row)

        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, STEPS * 2)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.countdown = QtWidgets.QLabel("Listo · 144 capturas · Esc para parar")
        self.countdown.setAlignment(QtCore.Qt.AlignCenter)
        self.countdown.setStyleSheet("font-size: 16px; font-weight: bold; color: #8fe388;")
        layout.addWidget(self.countdown)

        self.status = QtWidgets.QLabel("El giro X usa los 72 mapas EXR del complemento.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QtWidgets.QHBoxLayout()
        self.start_button = QtWidgets.QPushButton("Iniciar Y → X")
        self.start_button.setStyleSheet("background-color: #238636; color: white; font-weight: bold;")
        self.start_button.clicked.connect(self.start_sequence)
        buttons.addWidget(self.start_button)
        self.stop_button = QtWidgets.QPushButton("Parar (Esc)")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.cancel_sequence)
        buttons.addWidget(self.stop_button)
        layout.addLayout(buttons)

        self._apply_timer = QtCore.QTimer(self)
        self._apply_timer.setSingleShot(True)
        self._apply_timer.setInterval(350)
        self._apply_timer.timeout.connect(self._apply_current)

        self._countdown_timer = QtCore.QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._tick)

        self._escape_timer = QtCore.QTimer(self)
        self._escape_timer.setInterval(50)
        self._escape_timer.timeout.connect(self._poll_escape)

    def _choose_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Carpeta para guardar las capturas", self.path_edit.text())
        if folder:
            self.path_edit.setText(folder)

    def _on_value_changed(self, index):
        self.angle_label.setText(f"Inclinación X: {index * STEP_DEGREES}°")
        self._apply_timer.start()

    def _apply_current(self):
        index = self.slider.value()
        if self._base_environment is None:
            self.status.setText("Abre un proyecto con un entorno activo.")
            return
        try:
            if index == 0:
                substance_painter.display.set_environment_resource(self._base_environment)
                self.status.setText("Entorno original · X 0°")
                return

            resource_id = self._loaded.get(index)
            if resource_id is None:
                degrees = index * STEP_DEGREES
                path = os.path.join(self._map_dir, f"tilt_{index:03d}_{degrees:03d}.exr")
                imported = substance_painter.resource.import_session_resource(
                    path,
                    substance_painter.resource.Usage.ENVIRONMENT,
                    name=f"EnvTiltX_{degrees:03d}deg",
                    group="EnvTiltX",
                )
                resource_id = imported.identifier()
                self._loaded[index] = resource_id
            substance_painter.display.set_environment_resource(resource_id)
            self.status.setText(f"Entorno inclinado · X {index * STEP_DEGREES}°")
        except Exception as exc:
            self.status.setText(f"No se pudo aplicar el HDRI: {exc}")
            if self._running:
                self._stop_with_error(str(exc))

    def _window_rect(self):
        main_window = substance_painter.ui.get_main_window()
        rect = ctypes.wintypes.RECT()
        if not _user32.GetWindowRect(int(main_window.winId()), ctypes.byref(rect)):
            raise RuntimeError("No se pudo localizar la ventana de Painter.")
        return rect

    @staticmethod
    def _click_screen(x, y):
        _user32.SetCursorPos(int(x), int(y))
        _user32.mouse_event(0x0002, 0, 0, 0, 0)
        _user32.mouse_event(0x0004, 0, 0, 0, 0)

    def _click_ratio(self, x_ratio, y_ratio):
        rect = self._window_rect()
        width, height = rect.right - rect.left, rect.bottom - rect.top
        self._click_screen(rect.left + width * x_ratio, rect.top + height * y_ratio)

    def _set_world_alignment(self):
        self._click_ratio(ALIGNMENT_X, ALIGNMENT_Y)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(250, self._select_world_alignment)

    def _select_world_alignment(self):
        if not self._running:
            return
        try:
            self._click_ratio(ALIGNMENT_X, WORLD_ITEM_Y)
            QtWidgets.QApplication.processEvents()
            QtCore.QTimer.singleShot(250, self._begin_step)
        except Exception as exc:
            self._stop_with_error(str(exc))

    def start_sequence(self):
        if self._running:
            return
        if self._base_environment is None:
            QtWidgets.QMessageBox.warning(self, "Sin proyecto", "Abre un proyecto con un entorno activo.")
            return
        if not os.path.isfile(os.path.join(self._map_dir, "tilt_071_355.exr")):
            QtWidgets.QMessageBox.critical(self, "Faltan mapas EXR", "No se encuentran los mapas EnvTiltX.")
            return
        folder = self.path_edit.text().strip()
        if not folder:
            QtWidgets.QMessageBox.warning(self, "Falta la ruta", "Elige la carpeta de salida.")
            return
        try:
            os.makedirs(os.path.join(folder, "eje_Y"), exist_ok=True)
            os.makedirs(os.path.join(folder, "eje_X"), exist_ok=True)
        except OSError as exc:
            QtWidgets.QMessageBox.critical(self, "No se puede guardar", str(exc))
            return

        self._output_folder = folder
        self._running = True
        self._phase = "Y"
        self._step = 1
        self.progress.setValue(0)
        self.slider.setEnabled(False)
        self.path_edit.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.wait_spin.setEnabled(False)
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self._escape_timer.start()
        self.countdown.setText("Preparando giro Y…")
        self.status.setText("Ajustando Environment Alignment a World…")
        self._set_world_alignment()

    def _begin_step(self):
        if not self._running:
            return
        try:
            if self._phase == "Y":
                fraction = self._step / STEPS
                x = ROTATION_X_MIN + fraction * (ROTATION_X_MAX - ROTATION_X_MIN)
                self._click_ratio(x, ROTATION_Y)
                phase_number = self._step
                degree = self._step * STEP_DEGREES
            else:
                index = self._step % STEPS
                self.slider.setValue(index)
                phase_number = STEPS + self._step
                degree = index * STEP_DEGREES
            self.progress.setValue(phase_number - 1)
            self._remaining = self.wait_spin.value()
            self.countdown.setText(f"Eje {self._phase} · paso {self._step}/72 · {self._remaining} s")
            self.status.setText(f"Aplicando {degree}° · la cámara no se mueve")
            self._countdown_timer.start()
        except Exception as exc:
            self._stop_with_error(str(exc))

    def _tick(self):
        if not self._running:
            return
        self._remaining -= 1
        if self._remaining > 0:
            self.countdown.setText(
                f"Eje {self._phase} · paso {self._step}/72 · {self._remaining} s")
            return
        self._countdown_timer.stop()
        try:
            self._capture_frame()
        except Exception as exc:
            self._stop_with_error(str(exc))
            return

        if self._step < STEPS:
            self._step += 1
        elif self._phase == "Y":
            self._phase = "X"
            self._step = 1
        else:
            self._finish_sequence()
            return
        self._begin_step()

    def _capture_frame(self):
        axis_folder = "eje_Y" if self._phase == "Y" else "eje_X"
        output_path = os.path.join(
            self._output_folder, axis_folder, f"paso_{self._step:03d}.png")
        index = self._step if self._phase == "Y" else STEPS + self._step
        self.progress.setValue(index)

        viewport = substance_painter.ui.get_main_window().centralWidget()
        width = max(640, viewport.width())
        height = max(480, viewport.height())
        temporary_path = os.path.splitext(output_path)[0] + ".bmp"
        _painter_display.save_viewport(temporary_path, width, height, False)
        image = QtGui.QImage(temporary_path)
        if image.isNull():
            raise RuntimeError("Painter no devolvió una captura de visor válida.")
        if not image.save(output_path, "PNG"):
            raise RuntimeError(f"No se pudo escribir {output_path}")
        try:
            os.remove(temporary_path)
        except OSError:
            pass
        self.countdown.setText(
            f"Guardada · {self._phase} {self._step}/72 · {self._remaining}s")

    def _poll_escape(self):
        if _user32.GetAsyncKeyState(VK_ESCAPE) & 0x8001:
            self.cancel_sequence()

    def cancel_sequence(self):
        if not self._running:
            return
        self._running = False
        self._countdown_timer.stop()
        self._escape_timer.stop()
        self._apply_timer.stop()
        self._restore_controls()
        self.countdown.setText("Secuencia detenida con Esc")
        self.status.setText(
            f"Guardadas hasta ahora: {self.progress.value()} capturas. El estado actual se conserva.")

    def _finish_sequence(self):
        self._running = False
        self._escape_timer.stop()
        self._restore_controls()
        self.progress.setValue(STEPS * 2)
        self.countdown.setText("Completado · 144 PNG guardados")
        self.status.setText(
            f"eje_Y y eje_X dentro de: {self._output_folder}")

    def _stop_with_error(self, message):
        self._running = False
        self._countdown_timer.stop()
        self._escape_timer.stop()
        self._apply_timer.stop()
        self._restore_controls()
        self.countdown.setText("Proceso detenido por un error")
        self.status.setText(message)
        QtWidgets.QMessageBox.critical(self, "Secuencia de Painter", message)

    def _restore_controls(self):
        self.slider.setEnabled(True)
        self.path_edit.setEnabled(True)
        self.browse_button.setEnabled(True)
        self.wait_spin.setEnabled(True)
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)


def start_plugin():
    global _WIDGET
    _WIDGET = EnvironmentTurntable()
    substance_painter.ui.add_dock_widget(_WIDGET)


def close_plugin():
    global _WIDGET
    if _WIDGET is not None:
        _WIDGET._running = False
        _WIDGET._countdown_timer.stop()
        _WIDGET._escape_timer.stop()
        _WIDGET._apply_timer.stop()
        substance_painter.ui.delete_ui_element(_WIDGET)
        _WIDGET = None
