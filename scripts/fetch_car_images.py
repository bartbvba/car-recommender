"""Zoekt per automodel een foto op Wikipedia (Wikimedia Commons, vrije licenties).

Schrijft frontend/car-images.json: {"Merk Model": {"src": <thumbnail-url>, "file": <bestandsnaam>}}.
De website toont die foto's met een link naar de bron (bronvermelding).

Gebruik:  python scripts/fetch_car_images.py
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed" / "cars_clean.csv.gz"
OUT = ROOT / "frontend" / "car-images.json"
API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "car-recommender-student-project/1.0 (educational)"}

# Wikipedia-titel als die afwijkt van "Merk Model"
TITLES = {
    "Mazda Mazda2": "Mazda2",
    "Mazda Mazda3": "Mazda3",
    "Mazda Mazda6": "Mazda6",
    "Audi e-tron": "Audi Q8 e-tron",
    "Hyundai Ioniq": "Hyundai Ioniq Electric",
    "Ford Fusion": "Ford Fusion (Americas)",
    "Kia Optima": "Kia K5",
    "Honda Civic Type R": "Honda Civic Type R",
    "Lexus ES": "Lexus ES",
    "Chevrolet Bolt": "Chevrolet Bolt EV",
    "BMW M3": "BMW M3",
    "Ford F-150": "Ford F-Series",
}


def lookup(titles: list[str]) -> dict[str, dict]:
    params = {
        "action": "query", "format": "json", "redirects": 1, "prop": "pageimages",
        "piprop": "thumbnail|name", "pithumbsize": 640, "titles": "|".join(titles),
    }
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)["query"]
    # titel -> uiteindelijke paginatitel (na normalisatie en redirects)
    final = {t: t for t in titles}
    for step in ("normalized", "redirects"):
        for item in data.get(step, []):
            for t, cur in final.items():
                if cur == item["from"]:
                    final[t] = item["to"]
    pages = {p["title"]: p for p in data["pages"].values()}
    result = {}
    for t, page_title in final.items():
        page = pages.get(page_title, {})
        if "thumbnail" in page:
            result[t] = {"src": page["thumbnail"]["source"].split("?")[0], "file": page.get("pageimage")}
    return result


def main():
    cars = pd.read_csv(DATA, usecols=["make", "model"]).drop_duplicates()
    names = sorted((cars["make"] + " " + cars["model"]).tolist())
    titles = {name: TITLES.get(name, name) for name in names}

    found = {}
    todo = list(titles.items())
    for i in range(0, len(todo), 40):  # de API aanvaardt max. 50 titels per keer
        chunk = todo[i:i + 40]
        images = lookup([title for _, title in chunk])
        for name, title in chunk:
            if title in images:
                found[name] = images[title]
        time.sleep(1)

    OUT.write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
    missing = [n for n in names if n not in found]
    print(f"{len(found)}/{len(names)} foto's gevonden -> {OUT.relative_to(ROOT)}")
    if missing:
        print("Zonder foto:", ", ".join(missing))


if __name__ == "__main__":
    main()
