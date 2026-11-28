# INCIQ AI — Personal-Care Ingredient Analyzer (v2)

A local Flask prototype for reading and comparing ingredient labels from shampoos, conditioners, face washes, moisturizers and sunscreens.

## What's improved in v2
- Expanded local ingredient reference from the original starter set to 71 entries.
- Added the shampoo ingredients supplied during development, including Piroctone Olamine, Climbazole, Disodium Laureth Sulfosuccinate, Cocamide MEA, Dimethiconol, Polyquaterniums, PEG-45M and others.
- Alias-aware matching and matching of known INCI names inside noisy explanatory text.
- Conservative unknown-name handling: ordinary explanatory prose is filtered instead of being dumped into “Not recognized yet”.
- Added a neutral “Context dependent” assessment for entries where a blanket low-concern/caution label would be misleading.
- Added a `/health` endpoint and both `/` and `/inciq-ai` homepage routes.
- Improved OCR image orientation, contrast and upscaling; uploaded temporary images are removed after processing.
- Ingredient source links are shown where a source has been recorded.

## Important technical scope
This version uses a curated local JSON dictionary, aliases and deterministic text matching. It is **not yet a trained machine-learning or generative-AI model**, and it does not independently browse the web when a new ingredient is entered. Unknown names remain unverified; they are not automatically classified as harmful.

The current database is a development reference, not a complete or jurisdiction-independent regulatory database. A “Low concern” label is not a safety certification. A “Context dependent” label means the name alone is insufficient for a simple assessment. Ingredient functions are typical formulation roles, not proof of product efficacy.

## Requirements
- Python 3.10+
- Flask
- Pillow
- pytesseract
- Tesseract OCR executable for image analysis

## Run locally (Windows PowerShell)

```powershell
cd path\to\INCIQ_AI_Web_App
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open either:
- `http://127.0.0.1:5000/`
- `http://127.0.0.1:5000/inciq-ai`

Keep the terminal running while using the website. Check `http://127.0.0.1:5000/health` to see whether the app is running and whether OCR was detected.

## OCR setup on Windows
Install Tesseract OCR separately. The app automatically checks the common installation path:
`C:\Program Files\Tesseract-OCR\tesseract.exe`

If you installed it elsewhere, set `pytesseract.pytesseract.tesseract_cmd` near the OCR import in `app.py` to the actual path. The Python package `pytesseract` is only a wrapper; it does not install the Tesseract executable.

## Data model
Each entry in `data/ingredients.json` can contain:
- `function`: typical cosmetic formulation role
- `level`: educational assessment label, not a safety verdict
- `explanation`: short plain-language explanation
- `tags`: used for limited personalization rules
- `aliases`: alternative spellings or names accepted by the matcher
- `references`: optional source links and what they support
- `evidence_note`: limitations on interpretation

## Limitations and next steps
- Ingredient labels usually do not disclose exact concentrations.
- OCR can misread small, curved, reflective or low-resolution packaging text. Always compare extracted text with the physical label.
- Product category, concentration, formula, exposure, local regulation and individual response matter.
- The matching engine is dictionary-based. A robust next release should add a validated INCI synonym dataset, formal parser tests, product-category-aware regulatory data, and an evidence-review workflow.
- Do not use this prototype to diagnose scalp/skin disease or make medical treatment decisions.
