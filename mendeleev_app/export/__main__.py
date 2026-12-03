"""`python -m mendeleev_app.export`: abre el diálogo de exportación suelto."""
import sys

from PySide6.QtWidgets import QApplication


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Mendeleev")
    app.setOrganizationName("Mendeleev")
    from . import open_export_dialog

    open_export_dialog(None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
