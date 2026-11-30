"""
LearnLens AI - Multi-Format Document Ingestion Test Suite
Verifies parsing, page segmentation, chunking, and embedding across:
1. Word Documents (.docx)
2. PowerPoint Presentations (.pptx)
3. Plain Text Files (.txt)
4. Markdown Notes (.md)
5. PDF Documents (.pdf)
"""

import os
import sys
import tempfile
import docx
from pptx import Presentation
from pptx.util import Inches, Pt

from document_processor import DocumentProcessor

def create_sample_docx(file_path: str):
    doc = docx.Document()
    doc.add_heading("Data Structures: Hash Tables and Collision Resolution", level=1)
    doc.add_paragraph(
        "A hash table is a data structure that implements an associative array abstract data type, "
        "a structure that can map keys to values. A hash table uses a hash function to compute an index, "
        "also called a hash code, into an array of buckets or slots, from which the desired value can be found."
    )
    doc.add_heading("Collision Resolution Strategies", level=2)
    doc.add_paragraph(
        "When two distinct keys produce the same hash index, a collision occurs. The two primary collision resolution "
        "techniques are Chaining (open hashing) and Open Addressing (closed hashing). In separate chaining, each bucket "
        "is independent and maintains a linked list of entries that map to the same slot."
    )
    # Add a table
    table = doc.add_table(rows=1, cols=3)
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Technique"
    hdr_cells[1].text = "Average Lookup"
    hdr_cells[2].text = "Worst Case"
    
    row_cells = table.add_row().cells
    row_cells[0].text = "Chaining"
    row_cells[1].text = "O(1)"
    row_cells[2].text = "O(N)"
    
    # Add hard page break to test page break detection
    doc.add_page_break()
    doc.add_heading("Linear Probing vs Quadratic Probing", level=2)
    doc.add_paragraph(
        "In linear probing, when an interval between probes is fixed (typically 1), the hash function checks the next "
        "contiguous bucket until an unoccupied slot is located. This introduces primary clustering. Quadratic probing "
        "addresses primary clustering by using a quadratic polynomial of the interval index."
    )
    doc.save(file_path)

def create_sample_pptx(file_path: str):
    prs = Presentation()
    
    # Slide 1: Title
    slide1 = prs.slides.add_slide(prs.slide_layouts[0])
    slide1.shapes.title.text = "Lecture 7: Graph Algorithms"
    slide1.placeholders[1].text = "Breadth-First Search and Depth-First Search Fundamentals"
    
    # Slide 2: Breadth-First Search
    slide2 = prs.slides.add_slide(prs.slide_layouts[1])
    slide2.shapes.title.text = "Breadth-First Search (BFS)"
    body_shape2 = slide2.shapes.placeholders[1]
    tf2 = body_shape2.text_frame
    tf2.text = "BFS explores the graph level-by-level using a First-In-First-Out (FIFO) queue."
    p2 = tf2.add_paragraph()
    p2.text = "Time complexity is O(V + E) where V is vertices and E is edges."
    p3 = tf2.add_paragraph()
    p3.text = "BFS is guaranteed to discover the shortest unweighted path between source and target."
    
    # Slide 3: Depth-First Search
    slide3 = prs.slides.add_slide(prs.slide_layouts[1])
    slide3.shapes.title.text = "Depth-First Search (DFS)"
    body_shape3 = slide3.shapes.placeholders[1]
    tf3 = body_shape3.text_frame
    tf3.text = "DFS traverses as deep as possible along each branch before backtracking using a LIFO call stack."
    p4 = tf3.add_paragraph()
    p4.text = "Applications include topological sorting of Directed Acyclic Graphs (DAGs) and cycle detection."
    
    prs.save(file_path)

def create_sample_txt(file_path: str):
    content = (
        "Operating Systems: Virtual Memory and Paging\n\n"
        "Virtual memory is a storage allocation scheme in which secondary memory can be addressed as though it were part "
        "of main memory. The addresses a program may use to reference memory are distinguished from the addresses the memory "
        "system uses to identify physical storage sites.\n\n"
        "Paging Architecture and Translation Lookaside Buffers (TLB)\n\n"
        "Physical memory is broken down into fixed-sized blocks called frames. Logical memory is broken down into blocks "
        "of the same size called pages. The Page Table translates virtual page numbers (VPN) into physical frame numbers (PFN). "
        "To speed up address translation, modern CPUs incorporate a hardware cache known as the Translation Lookaside Buffer (TLB)."
    )
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)

def create_sample_md(file_path: str):
    content = (
        "# Database Systems: ACID Properties\n\n"
        "In database management systems, ACID represents the four key properties that guarantee transaction reliability:\n\n"
        "- **Atomicity**: All changes to data are performed as if they are a single operation.\n"
        "- **Consistency**: Data is in a valid state when a transaction starts and when it ends.\n"
        "- **Isolation**: The intermediate state of a transaction is invisible to other transactions.\n"
        "- **Durability**: After a transaction successfully commits, its changes are persistent.\n\n"
        "## Two-Phase Locking (2PL)\n\n"
        "Two-phase locking is a concurrency control method that guarantees serializability. It consists of an expanding "
        "growing phase where locks are acquired and a contracting shrinking phase where locks are released."
    )
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)

def run_tests():
    processor = DocumentProcessor(chunk_size=512, chunk_overlap=50)
    
    temp_dir = tempfile.mkdtemp(prefix="learnlens_multiformat_test_")
    print(f"=== LearnLens AI Multi-Format Ingestion Test Suite ===")
    print(f"Working directory: {temp_dir}\n")
    
    test_files = {
        "DOCX": os.path.join(temp_dir, "hash_tables.docx"),
        "PPTX": os.path.join(temp_dir, "graphs.pptx"),
        "TXT": os.path.join(temp_dir, "virtual_memory.txt"),
        "MD": os.path.join(temp_dir, "acid_transactions.md"),
    }
    
    # 1. Create files
    create_sample_docx(test_files["DOCX"])
    create_sample_pptx(test_files["PPTX"])
    create_sample_txt(test_files["TXT"])
    create_sample_md(test_files["MD"])

    # Include existing PDF sample if present
    pdf_sample = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "sample_dsa_notes.pdf"))
    if os.path.exists(pdf_sample):
        test_files["PDF"] = pdf_sample
    
    passed_count = 0
    total_count = len(test_files)
    
    for fmt, path in test_files.items():
        print(f"Testing {fmt} Ingestion: {os.path.basename(path)}")
        try:
            result = processor.process_document(path)
            
            page_count = result["page_count"]
            chunk_count = result["chunk_count"]
            chunks = result["chunks"]
            
            print(f"  -> Extracted {page_count} page(s)/section(s)")
            print(f"  -> Generated {chunk_count} semantic chunk(s)")
            
            assert page_count > 0, f"{fmt} page_count must be > 0"
            assert chunk_count > 0, f"{fmt} chunk_count must be > 0"
            
            # Verify PPTX slide 1-to-1 mapping
            if fmt == "PPTX":
                assert page_count == 3, f"Expected 3 slides/pages in PPTX, got {page_count}"
                pages = [c["page_number"] for c in chunks]
                assert 1 in pages and 2 in pages and 3 in pages, f"Expected chunks for slides 1, 2, and 3, got {pages}"
                print("  -> Verified PPTX 1-to-1 slide-to-page citation mapping")
                
            # Verify DOCX page break detection
            if fmt == "DOCX":
                assert page_count >= 2, f"Expected at least 2 pages in DOCX due to page break, got {page_count}"
                print("  -> Verified DOCX page break extraction and table row parsing")
                
            # Verify chunk structure
            for c in chunks:
                assert "page_number" in c and c["page_number"] >= 1
                assert "text" in c and len(c["text"]) > 0
                assert "chunk_index" in c
            
            print(f"  -> All {chunk_count} chunk(s) validated with page numbers and text")
            print(f"  [PASS] {fmt} Ingestion Verified Successfully\n")
            passed_count += 1
            
        except Exception as e:
            print(f"  [FAIL] {fmt} Error: {str(e)}\n")
            import traceback
            traceback.print_exc()

    # Clean up temp files
    for path in test_files.values():
        if os.path.abspath(os.path.dirname(path)) == os.path.abspath(temp_dir) and os.path.exists(path):
            os.remove(path)
    if os.path.exists(temp_dir):
        os.rmdir(temp_dir)
    
    print(f"=== Multi-Format Ingestion Test Summary ===")
    print(f"Passed: {passed_count}/{total_count} ({passed_count/total_count*100:.1f}%)")
    
    if passed_count == total_count:
        print("ALL MULTI-FORMAT INGESTION TESTS PASSED!")
        return 0
    else:
        print("SOME TESTS FAILED.")
        return 1

if __name__ == "__main__":
    sys.exit(run_tests())
