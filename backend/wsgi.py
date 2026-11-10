from pathlib import Path

from dotenv import load_dotenv

# Percorso esplicito: sotto un server web (es. PythonAnywhere) la cartella corrente non è questa,
# e senza percorso le impostazioni di backend/.env non verrebbero lette.
load_dotenv(Path(__file__).resolve().with_name(".env"))

from app import create_app  # noqa: E402

app = create_app()
