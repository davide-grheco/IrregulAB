import datetime
import pandas as pd

from database.database import get_session
from database.models import Panel


def save_panel(
    lot: str,
    expiration_date: datetime.date,
    df: pd.DataFrame,
    manufacturer: str | None = None,
):
    """Insert or update a Panel row, keyed on the unique lot value."""
    manufacturer = manufacturer or "Unknown Manufacturer"
    with get_session() as session:
        existing = session.query(Panel).filter_by(lot=lot).first()
        if existing:
            existing.manufacturer = manufacturer
            existing.expiration_date = expiration_date
            existing.set_panel_data(df)
            session.add(existing)
        else:
            panel = Panel(lot=lot, manufacturer=manufacturer, expiration_date=expiration_date)
            panel.set_panel_data(df)
            session.add(panel)
        session.commit()


def get_panel_by_lot(lot: str) -> pd.DataFrame | None:
    with get_session() as session:
        panel = session.query(Panel).filter_by(lot=lot).first()
        return panel.get_panel_data() if panel else None


def list_all_panel_lots() -> list[str]:
    with get_session() as session:
        return [lot for (lot,) in session.query(Panel.lot).all()]


def delete_expired_panels(grace_period_days: int = 60):
    cutoff = datetime.date.today() - datetime.timedelta(days=grace_period_days)
    with get_session() as session:
        expired = session.query(Panel).filter(Panel.expiration_date < cutoff).all()
        for panel in expired:
            session.delete(panel)
        session.commit()
