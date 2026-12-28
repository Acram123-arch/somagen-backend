from pathlib import Path
from string import Template

def load_prompt(name:str)->Template:
    path = Path(__file__).parent/f'items/{name}.txt'
    return Template(path.read_text(encoding="utf-8"))

def load_score_rubric_prompt(name:str)->Template:
    path = Path(__file__).parent/f'guides/{name}.txt'
    return Template(path.read_text(encoding="utf-8"))