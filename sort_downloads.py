import os
import shutil
import re
from datetime import datetime

# ==============================================================================
# 1. ENVIRONMENT SETUP
# ==============================================================================
# We use a try-except block so the script doesn't crash if PyPDF2 isn't 
# installed in your specific MinGW environment.
try:
    import PyPDF2
    PDF_ENABLED = True
except ImportError:
    PDF_ENABLED = False
    print("--- [NOTICE] PyPDF2 not found. Content scanning is disabled. ---")

# ==============================================================================
# 2. CONFIGURATION (The "Brain")
# ==============================================================================
# We use 'r' (raw strings) to ensure Windows backslashes don't cause errors.
BASE_DIR = r"C:\Users\pingu\Downloads\projects\file sorter testing"
DOWNLOADS_DIR = os.path.join(BASE_DIR, "Downloads")
CLASSES_ROOT = os.path.join(BASE_DIR, "Classes", "Current Semester")
FALLBACK_ROOT = os.path.join(BASE_DIR, "Sorted Files")

# This map dictates which folder a file goes into based on its extension.
FILETYPE_MAP = {
    ".pdf": "Documents", ".docx": "Documents", ".doc": "Documents",
    ".png": "Images", ".jpg": "Images", ".jpeg": "Images", ".svg": "Images",
    ".xlsx": "Excel", ".csv": "Excel",
    ".pptx": "PowerPoint",
    ".mcdx": "Mathcad",
    ".zip": "Archives", ".iso": "System Images",
    ".mp4": "Videos", ".mov": "Videos"
}

# Key-Value pairs for class detection.
CLASS_MAPPING = {
    "EBGN321": ["ebgn321", "ebgn 321", "econ"], 
    "MEGN301": ["megn301", "megn 301", "301"],
    "MEGN381": ["megn381", "megn 381"],
    "CSCI220": ["csci220", "csci 220"],
    "FEA": ["fea", "finite element"],
    "307": ["307", "feedback control systems"]
}

# ==============================================================================
# 3. HELPER FUNCTIONS (The "Tools")
# ==============================================================================

def scan_pdf_content(file_path):
    """Opens a PDF and looks for class keywords on the first page."""
    if not PDF_ENABLED: return None
    try:
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            if len(reader.pages) > 0:
                # Extract text and convert to lowercase for easier matching
                text = reader.pages[0].extract_text().lower()
                for class_code, keywords in CLASS_MAPPING.items():
                    if any(k.lower() in text for k in keywords):
                        return class_code
    except:
        pass # If the PDF is encrypted or corrupted, just skip it.
    return None

def get_smart_names(filename, class_keywords=None):
    """
    Cleans the filename. 
    Returns: (identity, full_label)
    Example: 'Line_Study_1_250905.pdf' -> ('Line Study', 'Line Study 1')
    """
    stem = os.path.splitext(filename)[0]
    
    # regex: remove underscores/dashes and long 6+ digit timestamps
    clean = re.sub(r'[_\-\s]\d{6,}[_\-\s]?\d*', '', stem)
    
    # List of 'junk' words to strip out of the final filename
    noise = ["pdf", "word", "copy", "v1", "v2", "final", "draft"]
    if class_keywords: 
        noise += [k.lower() for k in class_keywords]
    
    for word in noise:
        clean = re.sub(rf"\b{word}\b", "", clean, flags=re.IGNORECASE)

    # Clean up formatting: underscore -> space, and Title Case
    clean = clean.replace("_", " ").replace("-", " ").title().strip()
    full_label = re.sub(r'\s+', ' ', clean)
    
    # The 'identity' is the folder name. It strips the trailing number 
    # so 'Line Study 1' and 'Line Study 5' share a folder.
    identity = re.sub(r'\s\d+$', '', full_label).strip()
    
    return (identity if identity else "General"), (full_label if full_label else "File")

def purge_empty_folders(path):
    """Deletes any subfolders that don't contain files."""
    for root, dirs, files in os.walk(path, topdown=False):
        for name in dirs:
            full_path = os.path.join(root, name)
            if name.lower() == "archive": continue # Don't touch Archives
            if not os.listdir(full_path):
                try:
                    os.rmdir(full_path)
                    print(f"[PURGED] {name}")
                except:
                    pass

# ==============================================================================
# 4. THE CORE ENGINE (The "Traffic Controller")
# ==============================================================================

def sort_files():
    """Main loop that scans Downloads and moves files."""
    if not os.path.exists(DOWNLOADS_DIR):
        print(f"Error: {DOWNLOADS_DIR} not found.")
        return

    # Get a list of only files (ignore sub-folders)
    files = [f for f in os.listdir(DOWNLOADS_DIR) if os.path.isfile(os.path.join(DOWNLOADS_DIR, f))]
    
    for file in files:
        src_path = os.path.join(DOWNLOADS_DIR, file)
        ext = os.path.splitext(file)[1].lower()
        
        # 1. Determine Class (Check filename keywords first)
        target_class = None
        for code, keywords in CLASS_MAPPING.items():
            if any(k.lower() in file.lower() for k in keywords):
                target_class = code
                break
        
        # 2. Detective Step: If no class found, scan PDF content
        if not target_class and ext == ".pdf":
            target_class = scan_pdf_content(src_path)
            if target_class:
                print(f"[DETECTIVE] Found {target_class} inside {file}")

        # 3. Determine the Type Folder (Images, Videos, Mathcad, etc.)
        type_folder = FILETYPE_MAP.get(ext, "Other")

        # 4. Build Destination Paths
        if target_class:
            # Case: It belongs to a specific class
            folder_id, file_label = get_smart_names(file, CLASS_MAPPING[target_class])
            dest_dir = os.path.join(CLASSES_ROOT, target_class, folder_id)
            new_name = f"{file_label} {target_class}{ext}"
        else:
            # Case: It goes to general 'Sorted Files'
            folder_id, file_label = get_smart_names(file)
            dest_dir = os.path.join(FALLBACK_ROOT, type_folder, folder_id)
            new_name = f"{file_label}{ext}"

        # 5. Move with Archive/Duplicate Protection
        os.makedirs(dest_dir, exist_ok=True)
        final_dest_path = os.path.join(dest_dir, new_name)
        
        if os.path.exists(final_dest_path):
            archive = os.path.join(dest_dir, "Archive")
            os.makedirs(archive, exist_ok=True)
            tag = datetime.now().strftime("%Y%m%d_%H%M%S")
            n, e = os.path.splitext(new_name)
            shutil.move(final_dest_path, os.path.join(archive, f"{n}_{tag}{e}"))

        try:
            shutil.move(src_path, final_dest_path)
            print(f"[SUCCESS] {file} -> {new_name}")
        except Exception as e:
            print(f"[ERROR] Could not move {file}: {e}")

    # 6. Final Housekeeping
    print("--- Starting Housekeeping ---")
    purge_empty_folders(CLASSES_ROOT)
    purge_empty_folders(FALLBACK_ROOT)

if __name__ == "__main__":
    sort_files()