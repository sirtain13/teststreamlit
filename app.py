import io, hashlib, csv
import pandas as pd
import streamlit as st

st.set_page_config(page_title="CSV Uploader", layout="wide")

st.title("📄 CSV Uploader (No data bundled)")
st.caption("อัปโหลดไฟล์ CSV ของคุณเพื่อสำรวจ/ดูข้อมูล — ไฟล์อยู่ที่ฝั่งผู้ใช้เท่านั้น ไม่แนบในโค้ด")

# ---------- Utilities ----------
def sniff_delimiter(sample: bytes, default=","):
    try:
        dialect = csv.Sniffer().sniff(sample.decode("utf-8", errors="ignore"), delimiters=[",",";","\t","|"])
        return dialect.delimiter
    except Exception:
        return default

def try_read_csv(file_bytes: bytes, sep, decimal, thousands, encoding, header_row, parse_dates_cols):
    # ลองอ่านหลาย encoding เมื่อเลือก "auto"
    encodings_to_try = [encoding] if encoding != "auto" else [
        # ลำดับที่มักใช้กับไฟล์ไทย
        "utf-8-sig","utf-8","cp874","tis-620","windows-874","cp1252","iso-8859-1","latin1"
    ]
    last_err = None
    for enc in encodings_to_try:
        try:
            return pd.read_csv(
                io.BytesIO(file_bytes),
                sep=sep,
                encoding=enc,
                decimal=decimal or ".",
                thousands=thousands or None,
                header=header_row,
                parse_dates=parse_dates_cols if parse_dates_cols else False,
                dtype_backend="pyarrow",
                on_bad_lines="skip",
                engine="python",
            ), enc
        except Exception as e:
            last_err = e
    raise last_err

@st.cache_data(show_spinner=False)
def load_dataframe(file_bytes: bytes, sep, decimal, thousands, encoding, header_row, parse_dates_cols):
    df, enc_used = try_read_csv(file_bytes, sep, decimal, thousands, encoding, header_row, parse_dates_cols)
    return df, enc_used

def df_info(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "column": df.columns,
        "dtype": df.dtypes.astype(str).values,
        "non_null": df.count().values,
        "nulls": df.isna().sum().values,
        "unique": [df[c].nunique(dropna=True) for c in df.columns],
    })

# ---------- Sidebar ----------
with st.sidebar:
    st.header("⚙️ Options")
    uploaded = st.file_uploader("อัปโหลดไฟล์ CSV", type=["csv"])
    enc = st.selectbox("Encoding", ["auto","utf-8-sig","utf-8","cp874","tis-620","windows-874","cp1252","iso-8859-1","latin1"], index=0)
    sep_mode = st.selectbox("Delimiter", ["auto", ", (comma)", "; (semicolon)", "\\t (tab)", "| (pipe)"], index=0)
    decimal = st.selectbox("สัญลักษณ์ทศนิยม (decimal)", [".",","], index=0)
    thousands = st.selectbox("สัญลักษณ์หลักพัน (thousands)", ["(ไม่มี)",",","."], index=0)
    thousands = None if thousands == "(ไม่มี)" else thousands

    header_choice = st.selectbox("แถวหัวตาราง (header row)", ["แถวแรก (0)","ไม่มีหัวตาราง"], index=0)
    header_row = 0 if header_choice == "แถวแรก (0)" else None

    parse_dates_hint = st.text_input("คอลัมน์วันที่ (คั่นด้วย ,) เช่น created_at,sale_date", value="")
    parse_dates_cols = [c.strip() for c in parse_dates_hint.split(",") if c.strip()] if parse_dates_hint else None

    st.markdown("---")
    st.caption("Tip: ถ้าไฟล์มีอักษรเพี้ยน ลองเปลี่ยน Encoding เป็น `utf-8-sig` หรือ `cp874/tis-620`")

# ---------- Main ----------
if uploaded is None:
    st.info("อัปโหลดไฟล์ CSV ทางแถบด้านซ้ายเพื่อเริ่มต้น")
else:
    file_bytes = uploaded.getvalue()
    # auto delimiter
    if sep_mode == "auto":
        sample = file_bytes[:4096]
        sep = sniff_delimiter(sample, default=",")
    else:
        sep = {", (comma)": ",", "; (semicolon)": ";", "\\t (tab)": "\t", "| (pipe)": "|"}[sep_mode]

    # ทำ key สำหรับ cache (เปลี่ยนเมื่อ option/ไฟล์เปลี่ยน)
    cache_key = hashlib.md5(file_bytes + str([sep, decimal, thousands, enc, header_row, parse_dates_cols]).encode()).hexdigest()

    with st.spinner("กำลังอ่านไฟล์..."):
        try:
            df, enc_used = load_dataframe(file_bytes, sep, decimal, thousands, enc, header_row, parse_dates_cols)
        except Exception as e:
            st.error(f"อ่านไฟล์ไม่สำเร็จ: {e}")
            st.stop()

    st.success(f"อ่านไฟล์สำเร็จ • แถว: {len(df):,} คอลัมน์: {df.shape[1]} • delimiter='{sep}' • encoding='{enc_used}'")

    # Preview
    st.subheader("👀 Preview")
    st.dataframe(df.head(100), use_container_width=True)

    # Quick info
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🔎 สรุปคอลัมน์")
        st.dataframe(df_info(df), use_container_width=True)
    with col2:
        st.subheader("📊 สถิติเบื้องต้น (ตัวเลข)")
        num_cols = df.select_dtypes(include="number").columns.tolist()
        if num_cols:
            st.dataframe(df[num_cols].describe().T, use_container_width=True)
        else:
            st.info("ไม่มีคอลัมน์ตัวเลข")

    # Simple chart
    st.subheader("📈 ตัวอย่างกราฟเร็ว")
    if num_cols:
        ycol = st.selectbox("เลือกคอลัมน์ตัวเลขเพื่อ plot", num_cols)
        st.line_chart(df[ycol], height=280, use_container_width=True)
    else:
        st.caption("อัปโหลดไฟล์ที่มีคอลัมน์ตัวเลขเพื่อดูกราฟ")

    # Download processed
    st.subheader("⬇️ ดาวน์โหลดข้อมูลที่อ่านแล้ว")
    out = io.BytesIO()
    df.to_csv(out, index=False).encode()
    st.download_button(
        "ดาวน์โหลดเป็น CSV (UTF-8)",
        data=out.getvalue(),
        file_name="processed.csv",
        mime="text/csv"
    )
