from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import json
import re
import uuid

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
DATA_FILE = BASE_DIR / "data" / "ingredients.json"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# OCR is available only when both the Python wrapper and the Tesseract
# executable can actually be called.
try:
    import pytesseract
    TESSERACT_EXE = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if TESSERACT_EXE.exists():
        pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_EXE)
    pytesseract.get_tesseract_version()
    OCR_AVAILABLE = True
except Exception as exc:
    pytesseract = None
    OCR_AVAILABLE = False
    print(f"OCR is unavailable: {exc}")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

with DATA_FILE.open("r", encoding="utf-8") as f:
    INGREDIENTS = json.load(f)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def clean_candidate(value):
    value = re.sub(r"^\s*(?:ingredients?|inci list|not recognized yet)\s*[:\-]?\s*", "", value, flags=re.I)
    value = re.sub(r"\([^)]*\)", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" \t\r\n.,;:*-•")

def ingredient_patterns():
    """Return longest canonical names and aliases first to avoid partial matches."""
    entries = []
    for canonical, item in INGREDIENTS.items():
        entries.append((canonical, canonical))
        for alias in item.get("aliases", []):
            entries.append((alias, canonical))
    return sorted(entries, key=lambda pair: len(pair[0]), reverse=True)

MATCH_PATTERNS = ingredient_patterns()

def find_known_ingredients(text):
    found = {}
    for label, canonical in MATCH_PATTERNS:
        # Flexible whitespace; boundaries avoid matching names inside longer words.
        escaped = re.escape(label).replace(r"\ ", r"\s+")
        pattern = re.compile(r"(?<![A-Za-z0-9])" + escaped + r"(?![A-Za-z0-9])", re.I)
        if pattern.search(text):
            found[canonical] = INGREDIENTS[canonical]
    return found

def looks_like_ingredient_name(candidate):
    """Conservative filter for unknown tokens; never label prose as an ingredient."""
    if not candidate or len(candidate) > 65:
        return False
    words = candidate.split()
    if not 1 <= len(words) <= 7:
        return False
    if re.search(r"[.!?]", candidate):
        return False
    prose_words = {
        "the", "and", "or", "with", "without", "used", "helps", "help", "that",
        "which", "this", "these", "those", "may", "can", "for", "from", "into",
        "by", "as", "is", "are", "was", "were", "contains", "supports",
        "promoting", "maintaining", "targets", "disrupts", "provides", "improve",
        "improves", "making", "ensures", "suitable", "effective", "clinical",
        "studies", "indicate", "sulfate-free", "paraben-free", "safety",
        "formulation", "notes", "additional", "ingredients", "moisturizers", "copilot", "search", "branding", "like", "dislike", "minimalist", "shampoo", "contains", "3.5%",
        "emollients", "preservatives", "adjusters", "surfactants", "agents"
    }
    if any(w.lower().strip(",") in prose_words for w in words):
        return False
    # Candidate should look like a label token, not a sentence fragment.
    return bool(re.search(r"[A-Za-z]", candidate)) and not candidate.lower().startswith(("http", "www"))

def extract_unknown_candidates(text, known_names):
    # Unknowns are collected only from list-like comma/semicolon/newline segments.
    # For AI-generated explanatory prose, only short label-like text before a colon
    # is considered, and generic sentences are discarded.
    segments = re.split(r"[,;\n]+", text)
    unknown = []
    known_lower = {x.lower() for x in known_names}
    for segment in segments:
        candidate = clean_candidate(segment)
        # A colon often separates an ingredient name from its explanation.
        if ":" in candidate:
            candidate = clean_candidate(candidate.split(":", 1)[0])
        if not candidate:
            continue
        if candidate.lower() in known_lower:
            continue
        if looks_like_ingredient_name(candidate):
            # Avoid adding a partial alias/name already found elsewhere.
            if not any(candidate.lower() == k.lower() for k in known_names):
                if candidate not in unknown:
                    unknown.append(candidate)
    return unknown

def analyze_ingredients(raw_text, profile=None):
    profile = profile or {}
    raw_text = raw_text or ""
    known = find_known_ingredients(raw_text)

    # Also parse ordinary comma-separated INCI lists. Exact segment matching
    # handles ingredients that were not found as a substring in OCR text.
    for segment in re.split(r"[,;\n]+", raw_text):
        candidate = clean_candidate(segment)
        if ":" in candidate:
            candidate = clean_candidate(candidate.split(":", 1)[0])
        for label, canonical in MATCH_PATTERNS:
            if candidate.casefold() == label.casefold():
                known[canonical] = INGREDIENTS[canonical]

    results = []
    for canonical, info in known.items():
        item = dict(info)
        item["ingredient"] = canonical
        item["recognition"] = "Recognized"
        results.append(item)
    results.sort(key=lambda x: x["ingredient"].casefold())

    unknown = extract_unknown_candidates(raw_text, known.keys())

    concerns = []
    skin_type = str(profile.get("skin_type", "")).lower()
    scalp_type = str(profile.get("scalp_type", "")).lower()
    sensitivities = [s.strip().lower() for s in str(profile.get("sensitivities", "")).split(",") if s.strip()]
    for item in results:
        tags = [t.lower() for t in item.get("tags", [])]
        if "fragrance" in tags and ("sensitive" in skin_type or "sensitive" in scalp_type):
            concerns.append(f"{item['ingredient']}: fragrance may be relevant for a sensitivity-prone profile; individual reactions vary.")
        if "potential_allergen" in tags and any(s in item["ingredient"].lower() for s in sensitivities):
            concerns.append(f"{item['ingredient']}: matches a sensitivity term you entered.")
        if "drying_surfactant" in tags and (skin_type == "dry" or scalp_type == "dry"):
            concerns.append(f"{item['ingredient']}: may feel drying for dry skin/scalp depending on the complete formula and exposure.")

    context_count = sum(1 for x in results if x.get("level") in ("Caution", "Potential concern", "Context dependent"))
    if not results:
        summary = "No ingredients from the current database were confidently matched. Try pasting the INCI list as printed on the package."
    elif context_count:
        summary = f"Matched {len(results)} ingredient(s). {context_count} have context-dependent notes or caution flags; these are not product safety verdicts."
    else:
        summary = f"Matched {len(results)} ingredient(s). No specific concern flags were triggered by this limited database; this does not certify the product as safe."
    return {
        "summary": summary,
        "recognized": results,
        "unknown": unknown,
        "personalized_notes": concerns,
        "recognition_note": "Recognized means the name matched this local reference database. It does not verify the product label, concentration, authenticity, safety or effectiveness.",
        "disclaimer": "Educational ingredient information only, not medical advice or a safety certification. Ingredient lists usually do not disclose exact concentrations. Formula, concentration, exposure, product category, local regulations and individual response all matter."
    }

def extract_text_from_image(path):
    if not OCR_AVAILABLE:
        raise RuntimeError("OCR is not configured. Install Tesseract OCR and the pytesseract/Pillow Python packages, then restart the app.")
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        # Upscale small label photos to improve OCR. Keep original aspect ratio.
        if image.width < 1400:
            scale = 1400 / image.width
            image = image.resize((1400, int(image.height * scale)))
        image = ImageEnhance.Contrast(image).enhance(1.5)
        image = image.filter(ImageFilter.SHARPEN)
        return pytesseract.image_to_string(image, config="--oem 3 --psm 6")

@app.route("/")
@app.route("/inciq-ai")
def home():
    return render_template("index.html", ocr_available=OCR_AVAILABLE)

@app.route("/health")
def health():
    return jsonify({"status": "ok", "ocr_available": OCR_AVAILABLE, "ingredient_count": len(INGREDIENTS)})

@app.route("/analyze", methods=["POST"])
def analyze():
    text = request.form.get("ingredients", "").strip()
    profile = {
        "skin_type": request.form.get("skin_type", ""),
        "scalp_type": request.form.get("scalp_type", ""),
        "sensitivities": request.form.get("sensitivities", "")
    }
    uploaded = request.files.get("product_image")
    extracted_text = ""
    if uploaded and uploaded.filename:
        if not allowed_file(uploaded.filename):
            return jsonify({"error": "Unsupported image format. Upload PNG, JPG, JPEG or WEBP."}), 400
        filename = f"{uuid.uuid4().hex}_{secure_filename(uploaded.filename)}"
        path = UPLOAD_DIR / filename
        uploaded.save(path)
        if not text:
            try:
                extracted_text = extract_text_from_image(path)
            except Exception as exc:
                return jsonify({"error": f"Could not read the uploaded image: {exc}"}), 422
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    combined = text if text else extracted_text
    if not combined.strip():
        message = "No ingredient text was found. Upload a sharper, well-lit image with the ingredient panel filling the frame, or paste the ingredient list."
        if not OCR_AVAILABLE:
            message += " OCR is currently unavailable on this computer."
        return jsonify({"error": message}), 400

    result = analyze_ingredients(combined, profile)
    result["extracted_text"] = extracted_text
    result["input_text"] = combined
    return jsonify(result)

@app.route("/compare", methods=["POST"])
def compare():
    data = request.get_json(silent=True) or {}
    first = analyze_ingredients(data.get("first", ""))
    second = analyze_ingredients(data.get("second", ""))
    a = {x["ingredient"].lower(): x for x in first["recognized"]}
    b = {x["ingredient"].lower(): x for x in second["recognized"]}
    return jsonify({
        "only_first": [a[k] for k in sorted(a.keys() - b.keys())],
        "only_second": [b[k] for k in sorted(b.keys() - a.keys())],
        "shared": [a[k] for k in sorted(a.keys() & b.keys())],
        "note": "Comparison shows matched ingredient names only. It does not determine which product is better or safer overall."
    })

if __name__ == "__main__":
    app.run(debug=True)
