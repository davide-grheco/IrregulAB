from django.apps import AppConfig


class AntibodyAnalysisConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "antibody_analysis"

    def ready(self):
        import logging
        import database.database as db
        db.init_db()
        try:
            db.create_tables()
        except Exception:
            logging.getLogger(__name__).warning(
                "Could not connect to the database at startup — "
                "requests requiring DB access will fail until it becomes available."
            )
