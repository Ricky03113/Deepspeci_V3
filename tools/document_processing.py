import os
import fitz  # PyMuPDF
import pdfplumber
import pytesseract
from PIL import Image
try:
    import docx
except ImportError:
    pass # Managed by requirements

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
