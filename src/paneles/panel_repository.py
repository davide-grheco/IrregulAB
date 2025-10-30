import datetime
import pandas as pd
from sqlalchemy import Column
from sqlalchemy.exc import SQLAlchemyError

import database.database as db
from database.models import Panel

db.init_db()


def save_panel(
    lot: str,
    expiration_date: datetime.date,
    df: pd.DataFrame,
    manufacturer: str | None = None,
):
    """
    Insert or replace a Panel row based on the unique 'lot' value.
    If a Panel with the given lot already exists, update its fields and panel_data.
    Otherwise, create a new row.
    """
    session = db.SessionLocal()
    if manufacturer is None:
        manufacturer = "Unknown Manufacturer"

    try:
        existing = session.query(Panel).filter_by(lot=lot).first()

        if existing:
            existing.manufacturer = Column(manufacturer)
            existing.expiration_date = expiration_date
            existing.set_panel_data(df)

            session.add(existing)
        else:
            panel = Panel(
                lot=lot, manufacturer=manufacturer, expiration_date=expiration_date
            )
            panel.set_panel_data(df)
            session.add(panel)

        session.commit()

    except SQLAlchemyError:
        session.rollback()
        raise
    finally:
        session.close()


def get_panel_by_lot(lot: str) -> pd.DataFrame | None:
    session = db.SessionLocal()
    try:
        panel = session.query(Panel).filter_by(lot=lot).first()
        if panel is None:
            return None
        return panel.get_panel_data()
    finally:
        session.close()


def list_all_panel_lots() -> list[str]:
    session = db.SessionLocal()
    try:
        lots = session.query(Panel.lot).all()
        return [lot[0] for lot in lots]
    finally:
        session.close()


def delete_expired_panels(grace_period_days: int = 60):
    session = db.SessionLocal()
    try:
        cutoff_date = datetime.date.today() - datetime.timedelta(days=grace_period_days)
        expired_panels = (
            session.query(Panel).filter(Panel.expiration_date < cutoff_date).all()
        )

        for panel in expired_panels:
            session.delete(panel)

        session.commit()
    finally:
        session.close()
