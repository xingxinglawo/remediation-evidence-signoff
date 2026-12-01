import csv
from io import StringIO
import json
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
import uvicorn

from engine import DESCRIPTION, TITLE, evaluate

HERE = Path(__file__).parent
app = FastAPI(title=TITLE)

def load_sample():
    return json.loads((HERE / "样例数据.json").read_text(encoding="utf-8"))

def run(data):
    try:
        return evaluate(data)
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError) as error:
        raise HTTPException(422, f"请检查 JSON 数据。{error}") from error

def safe_cell(value):
    value = str(value)
    if value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value

@app.get("/", response_class=HTMLResponse)
def home():
    page = (HERE / "index.html").read_text(encoding="utf-8")
    return page.replace("{{ title }}", TITLE).replace("{{ description }}", DESCRIPTION)

@app.get("/api/sample")
def sample():
    return load_sample()

@app.post("/api/evaluate")
def review(data: dict = Body()):
    return run(data)

@app.post("/api/report")
def report(data: dict = Body()):
    rows = run(data)["rows"]
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(rows[0])
    for row in rows:
        writer.writerow(safe_cell(value) for value in row.values())
    return Response(content="\ufeff" + stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="report.csv"'})

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
