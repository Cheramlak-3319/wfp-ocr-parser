# app.py
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from PIL import Image
import pytesseract
import io
import json
import os
import re

# ------------------------
# CONFIG
# ------------------------
app = FastAPI()
OUTPUT_FOLDER = "ocr_outputs"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Set full path to Tesseract executable (Windows)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ------------------------
# HELPER FUNCTIONS
# ------------------------
def parse_ocr_text_sections(text: str) -> list:
    """
    Parse OCR text into multiple tables by detecting 'Total' rows.
    Returns a list of dictionaries, one per table.
    """
    sections = []
    current_section = []

    lines = text.splitlines()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Skip table borders
        if re.match(r"^[-=_|]+$", line):
            continue
        current_section.append(line)
        # If line contains 'Total', treat as end of table
        if re.search(r"Total", line, re.IGNORECASE):
            sections.append(current_section)
            current_section = []

    result_list = []
    for sec in sections:
        section_dict = {}
        for line in sec:
            # Clean line
            line = re.sub(r"[|]+", "", line)
            line = re.sub(r"\s{2,}", " ", line)
            # Match last number
            match = re.search(r'(\d[\d,]*)\s*$', line)
            if match:
                price_str = match.group(1).replace(",", "")
                price = int(price_str)
                # Extract item name
                item_text = line[:match.start()].strip().rstrip(":")
                # Take first word as item name
                item = item_text.split()[0]
                # Avoid duplicates
                if item not in section_dict:
                    section_dict[item] = price
        if section_dict:
            result_list.append(section_dict)

    return result_list

# ------------------------
# FASTAPI ENDPOINT
# ------------------------
@app.post("/ocr")
async def ocr_image(file: UploadFile = File(...)):
    try:
        # 1️⃣ Read uploaded image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))

        # 2️⃣ Run OCR
        text = pytesseract.image_to_string(image)

        # 3️⃣ Parse OCR text into multiple tables
        result_list = parse_ocr_text_sections(text)

        if not result_list:
            return JSONResponse(
                content={"error": "No tables detected. Make sure the image is clear and OCR-friendly."},
                status_code=400
            )

        # 4️⃣ Save JSON file (optional)
        json_filename = os.path.join(OUTPUT_FOLDER, f"{file.filename}.json")
        with open(json_filename, "w") as f:
            json.dump(result_list, f, indent=4)

        # 5️⃣ Return JSON array
        return JSONResponse(content=result_list)

    except Exception as e:
        return JSONResponse(
            content={"error": str(e)},
            status_code=500
        )
