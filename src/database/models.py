from io import StringIO

from sqlalchemy import Column, Integer, String, Date, Text
from sqlalchemy.orm import DeclarativeBase
import pandas as pd


class Base(DeclarativeBase):
    pass


class Panel(Base):
    __tablename__ = "panels"

    id = Column(Integer, primary_key=True)
    lot = Column(String(100), nullable=False, unique=True)
    manufacturer = Column(String(100), nullable=True)
    expiration_date = Column(Date, nullable=True)
    panel_data_json = Column(Text, nullable=False)

    def set_panel_data(self, df: pd.DataFrame):
        self.panel_data_json = df.to_json(orient="split")

    def get_panel_data(self) -> pd.DataFrame:
        return pd.read_json(StringIO(self.panel_data_json), orient="split")
