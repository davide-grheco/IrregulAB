import datetime
import os

import pandas as pd
import pytest
from database.models import Panel
import database.database as db


os.environ["DATABASE_URL"] = "sqlite:///:memory:"


@pytest.fixture(scope="module")
def db_session():
    db.init_db()
    db.create_tables()
    session = db.SessionLocal()
    yield session
    session.close()


def test_panel_storage_and_retrieval(db_session):
    panel_text = """
    D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
    + + 0 0 + + 0 + 0 + nt nt + 0 + 0 0 + + 0 + + + 0 + 0
    + + 0 0 + 0 + + 0 + nt nt 0 + 0 + 0 + + + 0 + + 0 + 0
    + 0 + + 0 0 0 + 0 + nt nt + 0 + 0 0 + 0 + + + 0 0 + +
    0 + 0 + + 0 0 + 0 + nt nt 0 + + + + 0 0 0 + 0 + 0 + 0
    0 0 + + + 0 0 + 0 + nt nt 0 + 0 + 0 + + + 0 0 + 0 + +
    0 0 0 + + 0 + 0 0 + nt nt + 0 + 0 0 + + + 0 + + 0 + +
    0 0 0 + + 0 0 + 0 + nt nt 0 + 0 + + 0 0 + 0 + 0 0 + +
    + 0 0 + + 0 0 + 0 + nt nt 0 0 + + 0 + + 0 + 0 + 0 + +
    0 0 0 + + 0 0 + 0 + nt nt 0 + + 0 0 0 0 0 + 0 + + + +
    0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
    0 0 0 + + 0 0 + + + nt nt + 0 + + 0 + + + 0 + + 0 + 0
    """

    lines = panel_text.strip().splitlines()
    columns = lines[0].split()
    rows = [line.split() for line in lines[1:]]

    value_mapping = {"+": 1, "0": 0, "nt": -1}
    df = pd.DataFrame(rows, columns=columns).replace(value_mapping).astype(int)

    lot = "TEST_LOT_123"
    expiration = datetime.date(2025, 12, 31)

    panel = Panel(lot=lot, expiration_date=expiration, manufacturer="Test Manufacturer")
    panel.set_panel_data(df)

    db_session.add(panel)
    db_session.commit()

    loaded_panel = db_session.query(Panel).filter_by(lot=lot).first()
    loaded_df = loaded_panel.get_panel_data()

    pd.testing.assert_frame_equal(df, loaded_df)

    db_session.delete(loaded_panel)
    db_session.commit()
