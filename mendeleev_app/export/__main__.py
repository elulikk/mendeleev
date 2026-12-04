"""`python -m mendeleev_app.export`: abre el diálogo de exportación suelto."""
import sys

from PySide6.QtWidgets import QApplication


def main() -> int:
    from .. import identity

    identity.set_app_user_model_id()
    app = QApplication.instance() or QApplication(sys.argv)
    identity.apply(app)
    from . import open_export_dialog

    open_export_dialog(None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
