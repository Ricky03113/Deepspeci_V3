import os
import fitz  # PyMuPDF
import pdfplumber
import pytesseract
from PIL import Image
try:
    import docx
except ImportError:
    docx = None

def extract_text_from_pdf(file_path: str) -> str:
    text = ""
    try:
        doc = fitz.open(file_path)
        for i in range(len(doc)):
            page = doc[i]
            extracted = page.get_text()
            if extracted:
                text += extracted + "\n"
            
            # Extract images for OCR
            image_list = page.get_images(full=True)
            for img_index, img in enumerate(image_list):
                xref = img[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                
                temp_img_path = f"temp_page_{i}_img_{img_index}.png"
                with open(temp_img_path, "wb") as f:
                    f.write(image_bytes)
                
                try:
                    pil_img = Image.open(temp_img_path)
                    ocr_text = pytesseract.image_to_string(pil_img)
                    if ocr_text.strip():
                        text += ocr_text + "\n"
                except Exception as e:
                    print(f"OCR Error on {temp_img_path}: {e}")
                finally:
                    if os.path.exists(temp_img_path):
                        os.remove(temp_img_path)
    except Exception as e:
        print(f"Error reading PDF with PyMuPDF: {e}")
        # Fallback to pdfplumber
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    extracted = page.extract_text()
                    if extracted:
                        text += extracted + "\n"
        except Exception as e2:
            print(f"Error reading PDF with pdfplumber: {e2}")
            
    return text.strip()

def extract_text_from_docx(file_path: str) -> str:
    if docx is None:
        return "Error reading DOCX: python-docx is not installed. Run: pip install python-docx"
    try:
        doc = docx.Document(file_path)
        return "\n".join([paragraph.text for paragraph in doc.paragraphs])
    except Exception as e:
        return f"Error reading DOCX: {e}"

def extract_text_from_txt(file_path: str) -> str:
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error reading TXT: {e}"

def extract_text_from_image(file_path: str) -> str:
    try:
        pil_img = Image.open(file_path)
        return pytesseract.image_to_string(pil_img)
    except Exception as e:
        return f"Error running OCR: {e}"

def process_document(file_path: str) -> str:
    ext = file_path.lower().split('.')[-1]
    if ext == 'pdf':
        return extract_text_from_pdf(file_path)
    elif ext in ['doc', 'docx']:
        return extract_text_from_docx(file_path)
    elif ext in ['txt', 'md']:
        return extract_text_from_txt(file_path)
    elif ext in ['png', 'jpg', 'jpeg']:
        return extract_text_from_image(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")


def chunk_text(text: str, chunk_size: int = 2000, chunk_overlap: int = 300) -> list:
    """Split text into overlapping chunks using RecursiveCharacterTextSplitter."""
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        return splitter.split_text(text)
    except ImportError:
        # Fallback: simple chunking
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunks.append(text[start:end])
            start = end - chunk_overlap
        return chunks


# ── Deterministic Guardrails ─────────────────────────────────────

def has_valid_acceptance_criteria(stories: list) -> bool:
    """Check if ALL stories already have well-formed acceptance criteria."""
    return len(stories_needing_ac(stories)) == 0


def stories_needing_ac(stories: list) -> list[str]:
    """Return story IDs that need AC generation (missing or no GWT format)."""
    if not stories:
        return []
    needs_ac = []
    for story in stories:
        if not isinstance(story, dict):
            continue
        acs = story.get("acceptance_criteria", [])
        if not acs or not isinstance(acs, list) or len(acs) < 1:
            needs_ac.append(story.get("story_id", "?"))
            continue
        has_gwt = any(
            "given" in ac.lower() and "when" in ac.lower() and "then" in ac.lower()
            for ac in acs if isinstance(ac, str)
        )
        if not has_gwt:
            needs_ac.append(story.get("story_id", "?"))
    return needs_ac


def has_valid_story_format(stories: list) -> bool:
    """Check if stories already follow proper As a / I want / So that format."""
    if not stories:
        return False
    for story in stories:
        if not isinstance(story, dict):
            return False
        desc = story.get("description", "")
        if not desc or not isinstance(desc, str):
            return False
        dl = desc.lower()
        if "as a" not in dl or "i want" not in dl:
            return False
    return True
