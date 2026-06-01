import datetime
import pandas as pd
import pytest

from database.models import Panel
import database.database as db
from paneles.panel_repository import (
    save_panel,
    get_panel_by_lot,
    list_all_panel_lots,
    delete_expired_panels,
)


@pytest.fixture(scope="module")
def db_session():
    db.init_db()
    db.create_tables()
    session = db.SessionLocal()
    yield session
    session.close()


@pytest.fixture
def test_panel_df():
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
    return df


def test_save_panel(db_session, test_panel_df):
    lot = "TEST_LOT_SAVE"
    manufacturer = "BioRad"
    expiration_date = datetime.date(2025, 12, 31)

    save_panel(lot, expiration_date, test_panel_df, manufacturer)

    # Verify directly in the session
    panel = db_session.query(Panel).filter_by(lot=lot).first()
    assert panel is not None
    assert panel.lot == lot
    assert panel.expiration_date == expiration_date


def test_get_panel_by_lot(test_panel_df):
    lot = "TEST_LOT_GET"
    manufacturer = "BioRad"
    expiration_date = datetime.date(2025, 12, 31)

    save_panel(lot, expiration_date, test_panel_df, manufacturer)

    loaded_df = get_panel_by_lot(lot)
    assert loaded_df is not None
    pd.testing.assert_frame_equal(test_panel_df, loaded_df)


def test_list_all_panel_lots(test_panel_df):
    lot1 = "TEST_LOT_LIST_1"
    lot2 = "TEST_LOT_LIST_2"
    manufacturer = "BioRad"
    expiration_date = datetime.date(2025, 12, 31)

    save_panel(lot1, expiration_date, test_panel_df, manufacturer)
    save_panel(lot2, expiration_date, test_panel_df, manufacturer)

    lots = list_all_panel_lots()
    assert lot1 in lots
    assert lot2 in lots


def test_delete_expired_panels(test_panel_df):
    lot_old = "TEST_LOT_OLD"
    lot_fresh = "TEST_LOT_FRESH"
    manufacturer = "BioRad"

    old_expiration = datetime.date.today() - datetime.timedelta(days=60)
    fresh_expiration = datetime.date.today() + datetime.timedelta(days=60)

    save_panel(lot_old, old_expiration, test_panel_df, manufacturer)
    save_panel(lot_fresh, fresh_expiration, test_panel_df, manufacturer)

    delete_expired_panels(grace_period_days=30)

    lots = list_all_panel_lots()

    assert lot_old not in lots
    assert lot_fresh in lots
