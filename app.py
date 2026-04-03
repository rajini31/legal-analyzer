import os
from flask import Flask, render_template, request, send_from_directory
import spacy
import fitz  # PyMuPDF

app = Flask(__name__)

# Load SpaCy model
nlp = spacy.load('en_core_web_sm')

STANDARD_DOCS_FOLDER = "standard_documents/"

# -------------------------------
# Extract text from PDF
# -------------------------------
def extract_text_pdf(file_path):
    text = ""
    with fitz.open(file_path) as doc:
        for page in doc:
            text += page.get_text()
    return text


# -------------------------------
# Load standard documents
# -------------------------------
def load_standard_documents(doc_type):
    standards = {}

    for filename in os.listdir(STANDARD_DOCS_FOLDER):
        if doc_type not in filename:
            continue

        file_path = os.path.join(STANDARD_DOCS_FOLDER, filename)

        if filename.endswith(".pdf"):
            text = extract_text_pdf(file_path)
            standards[filename] = text

    return standards


# -------------------------------
# Filter important deviations
# -------------------------------
def filter_important_deviations(deviations, doc_type):
    important_keywords = {
        "partnership_agreement": ["Profit", "Termination", "Responsibilities"],
        "resume": ["Work Experience", "Education", "Skills"],
        "shareholder_agreement": ["Share Distribution", "Voting Rights", "Dividend Policy"],
        "employee_termination": ["Termination Date", "Severance Pay", "Non-Compete Clause"],
        "investment_contract": ["Investment Amount", "Return on Investment", "Termination"],
        "loan_agreement": ["Loan Amount", "Repayment Terms", "Interest Rate"]
    }

    keywords = important_keywords.get(doc_type, [])
    filtered = []
    seen = set()

    for dev in deviations:
        for keyword in keywords:
            if keyword.lower() in dev.lower() and dev not in seen:
                filtered.append(dev)
                seen.add(dev)

    return filtered


# -------------------------------
# Check deviations
# -------------------------------
def check_deviations(uploaded_text, standards):
    deviations = []

    for filename, standard_text in standards.items():
        clauses = standard_text.split("\n")

        for clause in clauses:
            clause = clause.strip()
            if clause and clause not in uploaded_text:
                deviations.append(clause)

    return deviations


# -------------------------------
# Highlight PDF
# -------------------------------
def highlight_pdf(input_path, output_path, doc_type):
    doc = fitz.open(input_path)
    standards = load_standard_documents(doc_type)

    deviations = []

    for page in doc:
        page_text = page.get_text("text")

        # Check deviations
        page_devs = check_deviations(page_text, standards)
        deviations.extend(page_devs)

        # Named Entity Recognition (GREEN)
        spacy_doc = nlp(page_text)
        for ent in spacy_doc.ents:
            for inst in page.search_for(ent.text):
                highlight = page.add_highlight_annot(inst)
                highlight.set_colors(stroke=(0, 1, 0))  # Green
                highlight.update()

        # Deviations (RED)
        for filename, standard_text in standards.items():
            clauses = standard_text.split("\n")

            for clause in clauses:
                clause = clause.strip()
                if clause and clause not in page_text:
                    for inst in page.search_for(clause):
                        highlight = page.add_highlight_annot(inst)
                        highlight.set_colors(stroke=(1, 0, 0))  # Red
                        highlight.update()

    deviations = filter_important_deviations(deviations, doc_type)

    doc.save(output_path)
    doc.close()

    return deviations


# -------------------------------
# ROUTES
# -------------------------------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'docFile' not in request.files:
        return "No file uploaded"

    file = request.files['docFile']
    doc_type = request.form.get('docType')

    if file.filename == '':
        return "No selected file"

    file_path = "uploaded.pdf"
    file.save(file_path)

    output_path = "highlighted_output.pdf"

    deviations = highlight_pdf(file_path, output_path, doc_type)

    os.remove(file_path)

    return render_template(
        'result.html',
        output_filename=output_path,
        deviations=deviations
    )


@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(".", filename, as_attachment=True)


# -------------------------------
# RUN
# -------------------------------
if __name__ == "__main__":
    app.run(debug=True)