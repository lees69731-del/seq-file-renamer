import io
import re
import tempfile
import zipfile
from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="업로드 순서 파일 리네이머",
    page_icon="🔢",
    layout="centered",
)
st.title("🔢 업로드 순서 기준 파일 순차 리네이머")
st.caption("업로드한 순서대로 시작 번호(예: 1, 01, 001, img_001)부터 이름을 바꾼 뒤 ZIP으로 다운로드합니다.")

if "upload_records" not in st.session_state:
    st.session_state.upload_records = []
if "seen_ids" not in st.session_state:
    st.session_state.seen_ids = set()
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

with st.sidebar:
    st.header("이름 규칙 설정")
    start_name = st.text_input(
        "시작 이름/번호",
        value="01",
        help="끝에 숫자가 있어야 합니다. 예: 1, 01, 001, scene_01",
    )
    step = st.number_input("번호 증가폭", min_value=1, max_value=1000, value=1, step=1)
    keep_extension = st.checkbox("원본 확장자 유지", value=True)

    st.divider()
    if st.button("업로드 목록 초기화", use_container_width=True):
        st.session_state.upload_records = []
        st.session_state.seen_ids = set()
        st.session_state.uploader_key += 1
        st.rerun()

match = re.match(r"^(.*?)(\d+)$", start_name.strip())
if not match:
    st.error("시작 이름은 반드시 숫자로 끝나야 합니다. 예: `1`, `01`, `001`, `img_001`")
    st.stop()

prefix, num_str = match.groups()
start_num = int(num_str)
width = len(num_str)


def format_seq_number(current_num: int) -> str:
    # '01' 시작(앞이 0이고 2자리)인 경우 10 이상부터 '010', '011'...처럼 이어지게 처리
    if num_str.startswith("0") and width == 2 and current_num >= 10:
        return f"0{current_num}"
    return str(current_num).zfill(width) if width > 1 else str(current_num)


uploaded_files = st.file_uploader(
    "파일을 선택하세요 (업로드된 순서대로 번호가 부여됩니다)",
    accept_multiple_files=True,
    key=f"file_uploader_{st.session_state.uploader_key}",
)

if uploaded_files:
    for f in uploaded_files:
        file_uid = f"{f.name}:{f.size}"
        if file_uid not in st.session_state.seen_ids:
            st.session_state.seen_ids.add(file_uid)
            st.session_state.upload_records.append({
                "id": file_uid,
                "name": f.name,
                "size": f.size,
                "file": f,
            })

records = st.session_state.upload_records

if not records:
    st.info("파일을 업로드하면 여기에 업로드 순서와 변경될 파일명이 표시됩니다.")
    st.stop()

st.subheader(f"업로드 순서 미리보기 ({len(records)}개 파일)")

preview_rows = []
zip_buffer = io.BytesIO()

with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_STORED) as zf:
    for idx, item in enumerate(records):
        current_num = start_num + (idx * step)
        formatted_num = format_seq_number(current_num)
        src_path = Path(item["name"])
        new_stem = f"{prefix}{formatted_num}"
        new_name = f"{new_stem}{src_path.suffix}" if keep_extension else new_stem

        uploaded_obj = item["file"]
        uploaded_obj.seek(0)
        with tempfile.NamedTemporaryFile(delete=True) as tmp:
            while True:
                chunk = uploaded_obj.read(1024 * 1024 * 4)
                if not chunk:
                    break
                tmp.write(chunk)
            tmp.flush()
            zf.write(tmp.name, arcname=new_name)

        preview_rows.append({
            "업로드 순서": idx + 1,
            "원본 파일명": item["name"],
            "변경 후 파일명": new_name,
            "용량(MB)": round(item["size"] / (1024 * 1024), 2),
        })

st.dataframe(preview_rows, use_container_width=True, hide_index=True)

last_num = start_num + (len(records) - 1) * step
last_formatted = format_seq_number(last_num)

zip_buffer.seek(0)
st.download_button(
    label="📦 이름 변경된 파일 ZIP 다운로드",
    data=zip_buffer,
    file_name=f"renamed_{start_name.strip()}_to_{prefix}{last_formatted}.zip",
    mime="application/zip",
    type="primary",
    use_container_width=True,
)
