import streamlit as st
import re
from collections import Counter
import pandas as pd
from PyPDF2 import PdfReader
from io import BytesIO

def process_pdf(uploaded_file):
    # 1. Read PDF and extract lines
    reader = PdfReader(uploaded_file)
    lines = []

    for page in reader.pages:
        text = page.extract_text() or ""
        for ln in text.splitlines():
            ln = ln.strip()
            if ln:
                lines.append(ln)

    # 2. Extract first number (FirstCode) at the start of each line
    codes = []
    for ln in lines:
        m = re.match(r"^\s*(\d+)\s+", ln)
        if m:
            codes.append(m.group(1))
        else:
            codes.append("")

    # 3. Extract ItemCode from the FIRST [ ... ] that looks like an item code
    # We assume pattern like [01-15-0600-D3-5 ]
    item_codes = []
    for ln in lines:
        m = re.search(r"\[([0-9A-Z\-]+)\s*\]", ln)
        if m:
            item_codes.append(m.group(1))   # e.g. "01-15-0600-D3-5"
        else:
            item_codes.append("")

    # 4. Remove [ItemCode] from the line text so it doesn't repeat
    clean_lines = []
    for ln, ic in zip(lines, item_codes):
        if ic:
            code_str = re.escape(ic)  # escape hyphens etc.
            pattern = r"\[" + code_str + r"\s*\]"
            ln = re.sub(pattern, "", ln)
        clean_lines.append(ln.strip())

    # 5. Find most common non-empty FirstCode
    non_empty_codes = [c for c in codes if c]
    if non_empty_codes:
        main_code, count = Counter(non_empty_codes).most_common(1)[0]
    else:
        main_code, count = "", 0

    # 6. Build DataFrame
    df = pd.DataFrame({
        "FirstCode": codes,
        "RawLine": clean_lines,
        "ItemCode": item_codes
    })

    # 7. Split into main + other
    if main_code:
        df_main = df[df["FirstCode"] == main_code]
        df_other = df[df["FirstCode"] != main_code]
    else:
        # fallback: nothing detected
        df_main = df
        df_other = df.iloc[0:0]

    # 8. Convert to CSV bytes (UTF-8 with BOM for Excel)
    main_buffer = BytesIO()
    other_buffer = BytesIO()

    df_main.to_csv(main_buffer, index=False, encoding="utf-8-sig")
    df_other.to_csv(other_buffer, index=False, encoding="utf-8-sig")

    main_buffer.seek(0)
    other_buffer.seek(0)

    return main_code, count, main_buffer, other_buffer


# ===================== Streamlit UI =====================

st.title("PDF → CSV Stock Report Splitter")
st.write("Upload your รายงานสินค้า.pdf and I'll split it into two CSV files:")

st.markdown("""
- **Main CSV** = lines with the most common first code (e.g. 3191)  
- **Other CSV** = all other lines  
- Columns:  
  - `FirstCode` – first number on each line (e.g. 3191, 3024, ...)  
  - `RawLine` – cleaned line text (item code removed)  
  - `ItemCode` – item code from the first brackets (e.g. 01-15-0600-D3-5)
""")

uploaded_file = st.file_uploader("Upload PDF file", type=["pdf"])

if uploaded_file is not None:
    st.write("Processing file:", uploaded_file.name)

    try:
        main_code, count, main_csv, other_csv = process_pdf(uploaded_file)

        if main_code:
            st.success(f"Most common first code = {main_code} (count = {count})")
        else:
            st.warning("No leading numeric codes found. All lines will go into the main CSV.")

        st.download_button(
            label=f"⬇ Download MAIN CSV (FirstCode = {main_code or 'N/A'})",
            data=main_csv,
            file_name=f"report_main_{main_code or 'NA'}.csv",
            mime="text/csv"
        )

        st.download_button(
            label="⬇ Download OTHER CSV",
            data=other_csv,
            file_name="report_other.csv",
            mime="text/csv"
        )

    except Exception as e:
        st.error(f"Error while processing PDF: {e}")
else:
    st.info("Please upload รายงานสินค้า.pdf to begin.")
