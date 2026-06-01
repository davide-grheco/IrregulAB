import os

DB_PATH = os.environ.get("DB_PATH", "panels.db")

LISS_COLUMN = "LISS"
ENZYME_COLUMN = "ENZYME"
COLD_COLUMN = "COLD"
KNOWN_ANTIGENS = [
    "D",
    "C",
    "E",
    "c",
    "e",
    "Cw",
    "K",
    "k",
    "Kpa",
    "Kpb",
    "Jsa",
    "Jsb",
    "Fya",
    "Fyb",
    "Jka",
    "Jkb",
    "Lea",
    "Leb",
    "P1",
    "M",
    "N",
    "S",
    "s",
    "Lua",
    "Lub",
    "Xga",
]
DOSIS_PAIRS = (
    ("C", "c"),
    ("E", "e"),
    ("Fya", "Fyb"),
    ("Jka", "Jkb"),
    ("M", "N"),
    ("S", "s"),
)
ENZYME_POTENTIABLE = ["D", "C", "E", "c", "e", "Cw", "P1", "Jka", "Jkb", "Lea", "Leb"]
ENZYME_DESTROYABLE = ["M", "N", "S", "Fya", "Fyb", "Xga"]
COLD_POTENTIABLE = ["M", "N", "P1", "Lea", "Leb"]
VARIABLE_EXPRESSION_ANTIGENS = {"P1", "Lua", "Lub", "Ch", "Rg", "Kna", "Vel", "Ge", "S"}

MAX_TEST_RESULT = 4
POTENTIATED = 2
