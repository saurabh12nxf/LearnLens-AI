import os
import re
from typing import List, Dict, Any
import fitz  # PyMuPDF


class DocumentProcessor:
    """
    Handles PDF text extraction and semantic chunking with metadata preservation.
    Tracks exact page numbers so every retrieved chunk can be cited accurately.
    """

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def clean_text(raw_text: str) -> str:
        """Cleans extracted text by normalizing spaces and fixing broken line breaks."""
        if not raw_text:
            return ""
        # Replace carriage returns and multiple newlines
        cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        # Replace non-breaking spaces
        cleaned = cleaned.replace("\xa0", " ")
        # Collapse excessive newlines into paragraph breaks
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        # Collapse multiple horizontal whitespaces into single space
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        return cleaned.strip()

    def _segment_text_into_logical_pages(self, raw_text: str, target_chars_per_page: int = 2500) -> List[Dict[str, Any]]:
        """
        Segments long continuous text (from DOCX, TXT, or MD) into logical academic pages
        (~2,500 chars / ~500 words per page), respecting paragraph and sentence boundaries.
        """
        cleaned = self.clean_text(raw_text)
        if not cleaned:
            return []

        paragraphs = [p.strip() for p in re.split(r'\n\s*\n', cleaned) if p.strip()]
        if not paragraphs:
            return [{"page_number": 1, "text": cleaned, "char_count": len(cleaned)}]

        pages = []
        current_paras = []
        current_len = 0
        page_num = 1

        for p in paragraphs:
            p_len = len(p)
            if current_len + p_len + 2 <= target_chars_per_page or not current_paras:
                current_paras.append(p)
                current_len += p_len + 2
            else:
                page_text = "\n\n".join(current_paras).strip()
                pages.append({
                    "page_number": page_num,
                    "text": page_text,
                    "char_count": len(page_text),
                })
                page_num += 1
                current_paras = [p]
                current_len = p_len

        if current_paras:
            page_text = "\n\n".join(current_paras).strip()
            pages.append({
                "page_number": page_num,
                "text": page_text,
                "char_count": len(page_text),
            })

        return pages

    def extract_text_from_docx(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Extracts text from a Microsoft Word (.docx) document.
        Respects hard page breaks where present, otherwise segments into logical pages.
        Also extracts content from embedded tables.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DOCX file not found at: {file_path}")

        try:
            import docx
        except ImportError:
            raise ImportError("python-docx is required to parse .docx files. Please install it via 'pip install python-docx'.")

        doc = docx.Document(file_path)
        page_sections: List[str] = []
        current_section: List[str] = []

        for para in doc.paragraphs:
            text = para.text.strip()
            # Check for hard page breaks in paragraph runs
            has_page_break = False
            for run in para.runs:
                if "w:br" in run._element.xml and 'w:type="page"' in run._element.xml:
                    has_page_break = True
                    break

            if text:
                current_section.append(text)

            if has_page_break and current_section:
                page_sections.append("\n\n".join(current_section))
                current_section = []

        # Also extract table text
        for table in doc.tables:
            table_rows = []
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    table_rows.append(" | ".join(row_cells))
            if table_rows:
                current_section.append("\n".join(table_rows))

        if current_section:
            page_sections.append("\n\n".join(current_section))

        full_doc_text = "\n\n".join(page_sections).strip()
        if not full_doc_text:
            return []

        # If explicit page breaks yielded multiple pages, preserve them
        if len(page_sections) > 1:
            pages_data = []
            for idx, p_text in enumerate(page_sections, start=1):
                cleaned_p = self.clean_text(p_text)
                if cleaned_p:
                    pages_data.append({
                        "page_number": idx,
                        "text": cleaned_p,
                        "char_count": len(cleaned_p),
                    })
            return pages_data if pages_data else self._segment_text_into_logical_pages(full_doc_text)

        return self._segment_text_into_logical_pages(full_doc_text)

    def extract_text_from_pptx(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Extracts text from a PowerPoint presentation (.pptx).
        Maps each slide 1-to-1 to a page number for exact citation tracking.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PPTX file not found at: {file_path}")

        try:
            from pptx import Presentation
        except ImportError:
            raise ImportError("python-pptx is required to parse .pptx files. Please install it via 'pip install python-pptx'.")

        prs = Presentation(file_path)
        pages_data = []

        for slide_idx, slide in enumerate(prs.slides, start=1):
            slide_lines = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        para_text = "".join(run.text for run in para.runs).strip()
                        if para_text:
                            slide_lines.append(para_text)
                elif shape.has_table:
                    for row in shape.table.rows:
                        row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_cells:
                            slide_lines.append(" | ".join(row_cells))

            slide_text = "\n".join(slide_lines).strip()
            cleaned = self.clean_text(slide_text)
            if cleaned:
                pages_data.append({
                    "page_number": slide_idx,
                    "text": cleaned,
                    "char_count": len(cleaned),
                })

        return pages_data

    def extract_text_from_txt(self, file_path: str) -> List[Dict[str, Any]]:
        """Extracts text from a plain text (.txt) file into logical pages."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"TXT file not found at: {file_path}")

        raw_content = ""
        for encoding in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    raw_content = f.read()
                break
            except (UnicodeDecodeError, LookupError):
                continue

        return self._segment_text_into_logical_pages(raw_content)

    def extract_text_from_md(self, file_path: str) -> List[Dict[str, Any]]:
        """Extracts text from a Markdown (.md) file into logical pages."""
        return self.extract_text_from_txt(file_path)

    def extract_text(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Universal text extractor dispatcher supporting .pdf, .docx, .pptx, .txt, and .md files.
        """
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return self.extract_text_from_pdf(file_path)
        elif ext == ".docx":
            return self.extract_text_from_docx(file_path)
        elif ext == ".pptx":
            return self.extract_text_from_pptx(file_path)
        elif ext == ".txt":
            return self.extract_text_from_txt(file_path)
        elif ext in [".md", ".markdown"]:
            return self.extract_text_from_md(file_path)
        else:
            raise ValueError(
                f"Unsupported document format: '{ext}'. "
                "Supported formats are: PDF (.pdf), Word (.docx), PowerPoint (.pptx), Text (.txt), Markdown (.md)."
            )

    def extract_text_from_pdf(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Extracts text from each page of a PDF using PyMuPDF.

        Returns a list of dicts:
        [
            {"page_number": 1, "text": "Page content...", "char_count": 450},
            ...
        ]
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found at: {file_path}")

        pages_data = []
        doc = fitz.open(file_path)

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_text = page.get_text("text")
            cleaned = self.clean_text(page_text)

            pages_data.append({
                "page_number": page_idx + 1,  # 1-indexed for human readability
                "text": cleaned,
                "char_count": len(cleaned),
            })

        doc.close()
        return pages_data

    def chunk_document(self, pages_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Chunks the document using a sliding window approach with overlap.
        Preserves exact page numbers for each chunk.

        Returns list of chunks:
        [
            {
                "chunk_index": 0,
                "page_number": 1,
                "text": "Chunk text content...",
                "length": 502
            },
            ...
        ]
        """
        chunks = []
        global_chunk_idx = 0

        for page_info in pages_data:
            page_num = page_info["page_number"]
            page_text = page_info["text"]

            if not page_text or len(page_text.strip()) == 0:
                continue

            # If page is shorter than chunk_size, keep it as a single chunk
            if len(page_text) <= self.chunk_size:
                chunks.append({
                    "chunk_index": global_chunk_idx,
                    "page_number": page_num,
                    "text": page_text,
                    "length": len(page_text),
                })
                global_chunk_idx += 1
                continue

            # Sliding window chunking with sentence/paragraph boundary preference
            start = 0
            text_length = len(page_text)

            while start < text_length:
                end = start + self.chunk_size

                # If this is the last piece, take all remaining text
                if end >= text_length:
                    chunk_slice = page_text[start:text_length].strip()
                    if chunk_slice:
                        chunks.append({
                            "chunk_index": global_chunk_idx,
                            "page_number": page_num,
                            "text": chunk_slice,
                            "length": len(chunk_slice),
                        })
                        global_chunk_idx += 1
                    break

                # Look for natural breaking points (period, exclamation, question mark, newline)
                best_break = -1
                for punct in [". ", "?\n", "!\n", ".\n", "\n\n", "\n", " "]:
                    pos = page_text.rfind(punct, start + self.chunk_size // 2, end)
                    if pos != -1:
                        best_break = pos + len(punct)
                        break

                if best_break != -1 and best_break > start:
                    chunk_slice = page_text[start:best_break].strip()
                    advance = best_break - self.chunk_overlap
                else:
                    chunk_slice = page_text[start:end].strip()
                    advance = end - self.chunk_overlap

                if chunk_slice:
                    chunks.append({
                        "chunk_index": global_chunk_idx,
                        "page_number": page_num,
                        "text": chunk_slice,
                        "length": len(chunk_slice),
                    })
                    global_chunk_idx += 1

                start = max(advance, start + 1)

        return chunks

    def chunk_document_structural(self, pages_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Structure-aware chunking: splits by logical paragraphs (double newlines)
        and preserves complete sentence and paragraph boundaries up to chunk_size.
        """
        chunks = []
        global_chunk_idx = 0

        for page_info in pages_data:
            page_num = page_info["page_number"]
            page_text = page_info["text"]

            if not page_text or len(page_text.strip()) == 0:
                continue

            paragraphs = [p.strip() for p in re.split(r'\n\s*\n', page_text) if p.strip()]
            current_chunk = []
            current_len = 0

            for para in paragraphs:
                para_len = len(para)
                if current_len + para_len + 1 <= self.chunk_size:
                    current_chunk.append(para)
                    current_len += para_len + 1
                else:
                    if current_chunk:
                        chunk_content = "\n\n".join(current_chunk)
                        chunks.append({
                            "chunk_index": global_chunk_idx,
                            "page_number": page_num,
                            "text": chunk_content,
                            "length": len(chunk_content),
                        })
                        global_chunk_idx += 1
                        current_chunk = []
                        current_len = 0

                    if para_len > self.chunk_size:
                        # Fallback to sliding window for oversized paragraphs
                        sub_chunks = self.chunk_document([{"page_number": page_num, "text": para}])
                        for sc in sub_chunks:
                            sc["chunk_index"] = global_chunk_idx
                            chunks.append(sc)
                            global_chunk_idx += 1
                    else:
                        current_chunk.append(para)
                        current_len = para_len

            if current_chunk:
                chunk_content = "\n\n".join(current_chunk)
                chunks.append({
                    "chunk_index": global_chunk_idx,
                    "page_number": page_num,
                    "text": chunk_content,
                    "length": len(chunk_content),
                })
                global_chunk_idx += 1

        return chunks

    def process_document(self, file_path: str, strategy: str = "sliding_window") -> Dict[str, Any]:
        """
        Universal document processor supporting .pdf, .docx, .pptx, .txt, and .md.
        Extracts pages/sections and chunks the text into semantic fragments.
        Validates that the file contains extractable text to prevent indexing empty or unsupported content.
        """
        pages = self.extract_text(file_path)
        total_text_length = sum(p.get("char_count", 0) for p in pages)
        ext = os.path.splitext(file_path)[1].upper()
        if not pages or total_text_length == 0:
            raise ValueError(
                f"The uploaded {ext} document does not contain extractable text (e.g., scanned image, empty file, or non-text content). "
                f"Please upload a document with readable text."
            )

        if strategy == "structural":
            chunks = self.chunk_document_structural(pages)
        else:
            chunks = self.chunk_document(pages)

        if not chunks:
            raise ValueError(f"No valid text chunks could be extracted from this {ext} document.")

        return {
            "file_path": file_path,
            "filename": os.path.basename(file_path),
            "page_count": len(pages),
            "chunk_count": len(chunks),
            "strategy_used": strategy,
            "pages": pages,
            "chunks": chunks,
        }

    def process_pdf(self, file_path: str, strategy: str = "sliding_window") -> Dict[str, Any]:
        """Backwards-compatible wrapper delegating to universal process_document()."""
        return self.process_document(file_path, strategy=strategy)
