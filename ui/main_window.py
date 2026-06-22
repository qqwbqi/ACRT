"""
Main Window - ACRT Pro v2.0 Enterprise Suite UI
PySide6 (Qt for Python) based dashboard
"""
import sys, os, logging, threading, time
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QListWidgetItem, QTextEdit,
    QProgressBar, QLabel, QSplitter, QGroupBox, QMessageBox,
    QApplication, QMenuBar, QMenu
)
from PySide6.QtCore import Qt, Signal, QObject, QThread
from PySide6.QtGui import QFont, QAction

logger = logging.getLogger(__name__)

def _import_modules():
    import importlib
    modules = {}
    paths = [
        ("core.scanner", "scanner"),
        ("core.guid_uninstall", "guid_uninstall"),
        ("core.odis_engine", "odis_engine"),
        ("core.licensing_reset", "licensing_reset"),
        ("core.service_control", "service_control"),
        ("core.env_rebuilder", "env_rebuilder"),
        ("core.installer_fix", "installer_fix"),
        ("core.orchestrator", "orchestrator"),
        ("system.registry_cleaner", "registry_cleaner"),
        ("system.safe_cleaner", "safe_cleaner"),
        ("system.vc_redist_fix", "vc_redist_fix"),
    ]
    for mod_path, name in paths:
        try:
            modules[name] = importlib.import_module(mod_path)
        except ImportError:
            pass
    return modules


class LogHandler(logging.Handler):
    def __init__(self, signal_cb):
        super().__init__()
        self.signal = signal_cb
        self.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    def emit(self, record):
        try:
            self.signal.emit(self.format(record))
        except Exception:
            self.handleError(record)


class LogSignal(QObject):
    log_received = Signal(str)


class PipelineWorker(QObject):
    progress_signal = Signal(int, int, str)
    finished_signal = Signal(dict)
    error_signal = Signal(str)
    def __init__(self, pipeline_func):
        super().__init__()
        self.pipeline_func = pipeline_func
    def run(self):
        try:
            result = self.pipeline_func(
                progress_callback=lambda c, t, m: self.progress_signal.emit(c, t, m)
            )
            self.finished_signal.emit(result)
        except Exception as e:
            self.error_signal.emit(str(e))


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        self.modules = _import_modules()
        self.products = []
        self.selected_products = []
        self.pipeline_thread = None
        self.pipeline_worker = None
        self._init_ui()
        self._setup_logging()
        self._load_styles()
    
    def _init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("ACRT Pro v2.0 - Autodesk Cleanup & Repair Tool")
        self.setMinimumSize(1100, 700)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)
        
        # Title
        title = QLabel("Autodesk Cleanup & Repair Tool v2.0 - Enterprise Suite")
        title.setObjectName("titleLabel")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFixedHeight(36)
        main_layout.addWidget(title)
        
        # Splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # --- Left Panel: Software List ---
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 5, 0)
        
        left_label = QLabel("Detected Autodesk Products (Registry Scan)")
        left_label.setObjectName("sectionLabel")
        left_layout.addWidget(left_label)
        
        self.product_list = QListWidget()
        self.product_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.product_list.itemSelectionChanged.connect(self._on_selection_changed)
        left_layout.addWidget(self.product_list)
        
        list_buttons = QHBoxLayout()
        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_deselect_all = QPushButton("Deselect All")
        self.btn_deselect_all.clicked.connect(self._deselect_all)
        list_buttons.addWidget(self.btn_select_all)
        list_buttons.addWidget(self.btn_deselect_all)
        left_layout.addLayout(list_buttons)
        splitter.addWidget(left_panel)
        
        # --- Center Panel: Details ---
        center_panel = QWidget()
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(5, 0, 5, 0)
        
        center_layout.addWidget(self._make_label("Product Details"))
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setPlaceholderText("Select a product to see details...")
        center_layout.addWidget(self.detail_text)
        
        info_box = QGroupBox("System Status")
        info_layout = QVBoxLayout(info_box)
        self.lbl_count = QLabel("Products detected: 0")
        self.lbl_admin = QLabel("Administrator: Checking...")
        self.lbl_admin.setStyleSheet("color: gray;")
        info_layout.addWidget(self.lbl_count)
        info_layout.addWidget(self.lbl_admin)
        center_layout.addWidget(info_box)
        splitter.addWidget(center_panel)
        
        # --- Right Panel: Actions ---
        right_panel = QWidget()
        right_panel.setMaximumWidth(200)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(5, 0, 0, 0)
        
        right_layout.addWidget(self._make_label("Actions"))
        
        self.btn_scan = QPushButton("Scan System")
        self.btn_scan.clicked.connect(self._scan_system)
        right_layout.addWidget(self.btn_scan)
        
        self.btn_uninstall = QPushButton("Batch Uninstall")
        self.btn_uninstall.clicked.connect(self._batch_uninstall)
        self.btn_uninstall.setEnabled(False)
        right_layout.addWidget(self.btn_uninstall)
        right_layout.addSpacing(10)
        
        self.btn_clean_odis = QPushButton("Clean ODIS")
        self.btn_clean_odis.clicked.connect(self._clean_odis)
        right_layout.addWidget(self.btn_clean_odis)
        
        self.btn_reset_lic = QPushButton("Reset Licensing")
        self.btn_reset_lic.clicked.connect(self._reset_licensing)
        right_layout.addWidget(self.btn_reset_lic)
        
        self.btn_fix_vc = QPushButton("Install VC++ Redist")
        self.btn_fix_vc.clicked.connect(self._fix_vc)
        right_layout.addWidget(self.btn_fix_vc)
        
        self.btn_fix_installer = QPushButton("Fix Installer")
        self.btn_fix_installer.clicked.connect(self._fix_installer)
        right_layout.addWidget(self.btn_fix_installer)
        
        self.btn_rebuild_env = QPushButton("Rebuild Env")
        self.btn_rebuild_env.clicked.connect(self._rebuild_env)
        right_layout.addWidget(self.btn_rebuild_env)
        right_layout.addSpacing(10)
        
        self.btn_full_cleanup = QPushButton("Full Pipeline Cleanup")
        self.btn_full_cleanup.clicked.connect(self._full_cleanup)
        self.btn_full_cleanup.setObjectName("dangerButton")
        right_layout.addWidget(self.btn_full_cleanup)
        right_layout.addStretch()
        splitter.addWidget(right_panel)
        
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 1)
        main_layout.addWidget(splitter, 1)
        
        # --- Bottom Panel: Progress + Log ---
        bottom_panel = QWidget()
        bottom_layout = QVBoxLayout(bottom_panel)
        bottom_layout.setContentsMargins(0, 5, 0, 0)
        bottom_layout.setSpacing(4)
        
        progress_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(22)
        self.progress_label = QLabel("Ready")
        self.progress_label.setFixedWidth(300)
        progress_row.addWidget(self.progress_bar, 1)
        progress_row.addWidget(self.progress_label)
        bottom_layout.addLayout(progress_row)
        
        bottom_layout.addWidget(self._make_label("Operation Log"))
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumHeight(180)
        self.log_output.setPlaceholderText("Log output will appear here...")
        bottom_layout.addWidget(self.log_output)
        main_layout.addWidget(bottom_panel)
        
        # Menu Bar
        menubar = self.menuBar()
        file_menu = menubar.addMenu("File")
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        tools_menu = menubar.addMenu("Tools")
        clear_action = QAction("Clear Log", self)
        clear_action.triggered.connect(self.log_output.clear)
        tools_menu.addAction(clear_action)
        
        help_menu = menubar.addMenu("Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
        
        self._check_admin()
    
    def _make_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("sectionLabel")
        return lbl

    
    def _setup_logging(self):
        """Setup UI log handler."""
        self.log_signal = LogSignal()
        self.log_signal.log_received.connect(self._append_log)
        self.log_handler = LogHandler(self.log_signal)
        self.log_handler.setLevel(logging.INFO)
        logging.getLogger().addHandler(self.log_handler)
        
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
        os.makedirs(log_dir, exist_ok=True)
        fh = logging.FileHandler(os.path.join(log_dir, "audit.log"), encoding="utf-8")
        fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
        logging.getLogger().addHandler(fh)
        logging.getLogger().setLevel(logging.INFO)
    
    def _load_styles(self):
        """Apply dark theme stylesheet."""
        self.setStyleSheet("""
            QMainWindow { background-color: #1a1a2e; }
            QWidget { background-color: #1a1a2e; color: #e0e0e0; font-family: "Segoe UI","Microsoft YaHei",sans-serif; font-size: 13px; }
            QGroupBox { background-color: #16213e; border: 1px solid #0f3460; border-radius: 6px; margin-top: 12px; padding: 12px; font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 2px 8px; color: #e94560; }
            QPushButton { background-color: #0f3460; border: 1px solid #1a4a8a; border-radius: 6px; padding: 8px 16px; min-height: 28px; font-weight: bold; color: #e0e0e0; }
            QPushButton:hover { background-color: #1a4a8a; border-color: #e94560; }
            QPushButton:pressed { background-color: #0a1f3f; }
            QPushButton:disabled { background-color: #2a2a3e; color: #666; border-color: #333; }
            QPushButton#dangerButton { background-color: #e94560; border-color: #ff6b6b; color: white; }
            QPushButton#dangerButton:hover { background-color: #ff6b6b; }
            QListWidget { background-color: #16213e; border: 1px solid #0f3460; border-radius: 6px; padding: 4px; alternate-background-color: #1a2745; }
            QListWidget::item:selected { background-color: #0f3460; color: #e94560; }
            QListWidget::item:hover { background-color: #1a4a8a; }
            QTextEdit { background-color: #0d1117; border: 1px solid #0f3460; border-radius: 6px; padding: 6px; color: #c9d1d9; font-family: Consolas,"Courier New",monospace; font-size: 12px; }
            QProgressBar { background-color: #16213e; border: 1px solid #0f3460; border-radius: 4px; text-align: center; color: white; font-weight: bold; }
            QProgressBar::chunk { background-color: #e94560; border-radius: 3px; }
            QLabel#titleLabel { color: #e94560; padding: 4px; }
            QLabel#sectionLabel { color: #a0a0c0; font-weight: bold; padding: 2px 0; }
            QSplitter::handle { background-color: #0f3460; width: 2px; }
            QMenuBar { background-color: #16213e; border-bottom: 1px solid #0f3460; padding: 2px; }
            QMenuBar::item:selected { background-color: #0f3460; }
            QMenu { background-color: #16213e; border: 1px solid #0f3460; }
            QMenu::item:selected { background-color: #0f3460; }
        """)
    
    def _check_admin(self):
        try:
            import ctypes
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
            if is_admin:
                self.lbl_admin.setText("Administrator: Yes")
                self.lbl_admin.setStyleSheet("color: #4caf50; font-weight: bold;")
            else:
                self.lbl_admin.setText("Administrator: No (re-launch as admin)")
                self.lbl_admin.setStyleSheet("color: #ff6b6b; font-weight: bold;")
            return is_admin
        except Exception:
            self.lbl_admin.setText("Administrator: Unknown")
            return False
    
    def _append_log(self, message):
        self.log_output.append(message)
        sb = self.log_output.verticalScrollBar()
        sb.setValue(sb.maximum())
    
    def _on_selection_changed(self):
        items = self.product_list.selectedItems()
        self.selected_products = []
        if not items:
            self.detail_text.clear()
            self.btn_uninstall.setEnabled(False)
            return
        lines = []
        for item in items:
            p = item.data(Qt.ItemDataRole.UserRole)
            if p:
                self.selected_products.append(p)
                lines.append(f"Name:    {p.get('name', 'N/A')}")
                lines.append(f"GUID:    {p.get('guid', 'N/A')}")
                lines.append(f"Version: {p.get('version', 'N/A')}")
                lines.append("-" * 40)
        self.detail_text.setText(chr(10).join(lines))
        self.btn_uninstall.setEnabled(True)
    
    def _select_all(self):
        for i in range(self.product_list.count()):
            self.product_list.item(i).setSelected(True)
    
    def _deselect_all(self):
        self.product_list.clearSelection()
    
    def _set_buttons_enabled(self, enabled):
        for btn in [self.btn_scan, self.btn_uninstall, self.btn_clean_odis,
                    self.btn_reset_lic, self.btn_fix_vc, self.btn_fix_installer,
                    self.btn_rebuild_env, self.btn_full_cleanup,
                    self.btn_select_all, self.btn_deselect_all]:
            btn.setEnabled(enabled)
    
    def _update_progress(self, current, total, message):
        if total > 0:
            self.progress_bar.setValue(int((current / total) * 100))
            self.progress_label.setText(f"[{current}/{total}] {message}")
        else:
            self.progress_bar.setValue(0)
            self.progress_label.setText(message)
        QApplication.processEvents()
    
    def _run_in_thread(self, func):
        self._set_buttons_enabled(False)
        self.progress_bar.setValue(0)
        def wrapper():
            try:
                func()
            except Exception as e:
                logger.error(f"Operation failed: {e}")
                self.log_signal.log_received.emit(f"[ERROR] {e}")
            finally:
                self._set_buttons_enabled(True)
                self.progress_bar.setValue(0)
                self.progress_label.setText("Ready")
        threading.Thread(target=wrapper, daemon=True).start()
    
    def _run_pipeline_in_thread(self, pipeline_func):
        self._set_buttons_enabled(False)
        self.progress_bar.setValue(0)
        self.pipeline_thread = QThread()
        self.pipeline_worker = PipelineWorker(pipeline_func)
        self.pipeline_worker.moveToThread(self.pipeline_thread)
        self.pipeline_thread.started.connect(self.pipeline_worker.run)
        self.pipeline_worker.finished_signal.connect(self._on_pipeline_finished)
        self.pipeline_worker.error_signal.connect(self._on_pipeline_error)
        self.pipeline_worker.progress_signal.connect(self._update_progress)
        self.pipeline_worker.finished_signal.connect(self.pipeline_thread.quit)
        self.pipeline_thread.start()
    
    def _on_pipeline_finished(self, result):
        self._set_buttons_enabled(True)
        self.progress_bar.setValue(100)
        self.progress_label.setText("Pipeline Complete")
        s = result
        msg = f"Pipeline completed!\n\nTotal: {s.get('total',0)}\nCompleted: {s.get('completed',0)}\nFailed: {s.get('failed',0)}\nDuration: {s.get('total_duration',0):.1f}s"
        QMessageBox.information(self, "Pipeline Complete", msg)
        logger.info("Pipeline finished")
    
    def _on_pipeline_error(self, error_msg):
        self._set_buttons_enabled(True)
        self.progress_bar.setValue(0)
        self.progress_label.setText("Pipeline Failed")
        QMessageBox.critical(self, "Pipeline Error", f"Pipeline failed:\n{error_msg}")
        logger.error(f"Pipeline error: {error_msg}")

    
    # === Action Handlers ===
    
    def _scan_system(self):
        self.log_signal.log_received.emit("[INFO] Starting system scan...")
        self._update_progress(0, 1, "Scanning...")
        def scan():
            sm = self.modules.get("scanner")
            if not sm:
                logger.error("Scanner module not available")
                return
            result = sm.scan_all()
            products = result.get("products", [])
            self.product_list.clear()
            self.products = products
            self.lbl_count.setText(f"Products detected: {len(products)}")
            if not products:
                self.product_list.addItem(QListWidgetItem("No Autodesk products found"))
                logger.info("No Autodesk products detected")
            else:
                for p in products:
                    name = p.get("name", "Unknown")
                    ver = p.get("version", "")
                    display = f"{name}  [v{ver}]" if ver else name
                    item = QListWidgetItem(display)
                    item.setData(Qt.ItemDataRole.UserRole, p)
                    self.product_list.addItem(item)
                paths = result.get("paths", [])
                for path in paths:
                    logger.info(f"  Directory: {path}")
                logger.info(f"Scan complete: {len(products)} products found")
            QApplication.processEvents()
        self._run_in_thread(scan)
    
    def _batch_uninstall(self):
        if not self.selected_products:
            QMessageBox.warning(self, "Warning", "No products selected for uninstall.")
            return
        count = len(self.selected_products)
        reply = QMessageBox.question(self, "Confirm Uninstall",
            f"Are you sure you want to uninstall {count} product(s)?\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.log_signal.log_received.emit(f"[INFO] Starting batch uninstall of {count} products...")
        um = self.modules.get("guid_uninstall")
        if not um:
            return
        products_copy = list(self.selected_products)
        def do_uninstall():
            result = um.uninstall_batch(products_copy,
                progress_callback=lambda c, t, m: self._update_progress(c, t, m))
            logger.info(f"Batch uninstall: {result.get('success_count',0)} ok, {result.get('failed_count',0)} failed")
        self._run_in_thread(do_uninstall)
    
    def _clean_odis(self):
        self.log_signal.log_received.emit("[INFO] Starting ODIS cleanup...")
        om = self.modules.get("odis_engine")
        if not om:
            return
        def do():
            om.cleanup_odis(progress_callback=lambda c, t, m: self._update_progress(c, t, m))
        self._run_in_thread(do)
    
    def _reset_licensing(self):
        self.log_signal.log_received.emit("[INFO] Starting licensing reset...")
        lm = self.modules.get("licensing_reset")
        if not lm:
            return
        def do():
            lm.run_licensing_reset(progress_callback=lambda c, t, m: self._update_progress(c, t, m))
        self._run_in_thread(do)
    
    def _fix_vc(self):
        self.log_signal.log_received.emit("[INFO] Starting VC++ install...")
        vm = self.modules.get("vc_redist_fix")
        if not vm:
            return
        def do():
            vm.run_vc_install(progress_callback=lambda c, t, m: self._update_progress(c, t, m))
        self._run_in_thread(do)
    
    def _fix_installer(self):
        self.log_signal.log_received.emit("[INFO] Starting ALL installer fixes (1603/1625/1402/1935/0x80070005)...")
        fm = self.modules.get("installer_fix")
        if not fm:
            return
        def do():
            fm.run_installer_fix(progress_callback=lambda c, t, m: self._update_progress(c, t, m))
        self._run_in_thread(do)
    
    def _rebuild_env(self):
        self.log_signal.log_received.emit("[INFO] Starting environment rebuild...")
        em = self.modules.get("env_rebuilder")
        if not em:
            return
        def do():
            em.run_env_rebuild(progress_callback=lambda c, t, m: self._update_progress(c, t, m))
        self._run_in_thread(do)
    
    def _full_cleanup(self):
        if not self.products:
            reply = QMessageBox.question(self, "No Products",
                "No products scanned. Run cleanup without uninstall?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if reply != QMessageBox.StandardButton.Yes:
                return
        reply = QMessageBox.question(self, "Confirm Full Pipeline Cleanup",
            "Execute full cleanup pipeline?\n  Uninstall all -> Stop services -> Clean ODIS\n  Reset licensing -> Safe cleanup -> Registry\n  Fix installer -> Rebuild environment\n\nThis is destructive. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.log_signal.log_received.emit("[INFO] Starting full cleanup pipeline...")
        orch_mod = self.modules.get("orchestrator")
        if not orch_mod:
            logger.error("Orchestrator module not available")
            return
        def run_pipeline(progress_callback=None):
            from core.orchestrator import Orchestrator, create_default_pipeline
            orch = Orchestrator()
            create_default_pipeline(orch, self.modules, self.products)
            return orch.run(progress_callback)
        self._run_pipeline_in_thread(run_pipeline)
    
    def _show_about(self):
        QMessageBox.about(self, "About ACRT Pro v2.0",
            "Autodesk Cleanup & Repair Tool v2.0 Enterprise Suite\n\n"
            "Registry-based scanning, GUID-based msiexec uninstall,\n"
            "ODIS/Licensing/Service cleanup, installer fix, env rebuild.\n\n"
            "Must run as Administrator.")
    
    def closeEvent(self, event):
        if self.pipeline_thread and self.pipeline_thread.isRunning():
            reply = QMessageBox.question(self, "Confirm Exit",
                "A pipeline is running. Close anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.pipeline_thread.quit()
            self.pipeline_thread.wait(3000)
        event.accept()
