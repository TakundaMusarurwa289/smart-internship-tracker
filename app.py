import os
import re
from io import BytesIO
from datetime import date

import pandas as pd
import streamlit as st
from PyPDF2 import PdfReader
from docx import Document

# =========================
# CONFIG
# =========================
st.set_page_config(
    page_title="Smart Internship Tracker",
    page_icon="📌",
    layout="wide"
)

CSV_FILE = "applications.csv"
REQUIRED_COLUMNS = ["Company", "Role", "Status", "Date Applied", "Match Score"]

STRONG_MATCH_THRESHOLD = 75
DECENT_MATCH_THRESHOLD = 50
MAX_KEYWORDS_DISPLAY = 12

# =========================
# STYLING
# =========================
st.markdown("""
<style>
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
}
.main-title {
    font-size: 2.2rem;
    font-weight: 700;
    margin-bottom: 0.2rem;
}
.subtext {
    color: #6b7280;
    margin-bottom: 1.2rem;
}
.section-card {
    padding: 1rem;
    border-radius: 16px;
    border: 1px solid rgba(120, 120, 120, 0.2);
    background-color: rgba(255, 255, 255, 0.02);
    margin-bottom: 1rem;
}
.skill-tag-match {
    display: inline-block;
    padding: 0.35rem 0.7rem;
    margin: 0.25rem;
    border-radius: 999px;
    background-color: rgba(34, 197, 94, 0.15);
    border: 1px solid rgba(34, 197, 94, 0.35);
    font-size: 0.9rem;
}
.skill-tag-missing {
    display: inline-block;
    padding: 0.35rem 0.7rem;
    margin: 0.25rem;
    border-radius: 999px;
    background-color: rgba(245, 158, 11, 0.15);
    border: 1px solid rgba(245, 158, 11, 0.35);
    font-size: 0.9rem;
}
.small-muted {
    color: #6b7280;
    font-size: 0.9rem;
}
</style>
""", unsafe_allow_html=True)


# =========================
# HELPERS
# =========================
def ensure_csv_exists():
    """Create the CSV file with required columns if it doesn't exist."""
    if not os.path.exists(CSV_FILE):
        df = pd.DataFrame(columns=REQUIRED_COLUMNS)
        df.to_csv(CSV_FILE, index=False)


def normalize_text(text: str) -> str:
    """Lowercase and remove extra whitespace."""
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize_text(text: str) -> set:
    """
    Convert text into a set of meaningful keywords.
    Very simple keyword extraction for a student project.
    """
    stopwords = {
        "the", "and", "or", "a", "an", "to", "for", "of", "in", "on", "with",
        "is", "are", "be", "as", "by", "at", "from", "that", "this", "it",
        "will", "can", "you", "your", "we", "our", "their", "they", "them",
        "has", "have", "had", "using", "use", "used", "required", "preferred",
        "job", "role", "work", "working", "candidate", "skills", "skill",
        "experience", "responsibilities", "responsibility", "ability",
        "including", "such", "must", "should", "who", "what", "when", "where",
        "about", "into", "than", "then", "also", "all", "any", "more", "most"
    }

    words = re.findall(r"[a-zA-Z][a-zA-Z0-9\-\+#\.]{1,}", text.lower())
    keywords = {word for word in words if word not in stopwords and len(word) > 2}
    return keywords


def extract_text_from_pdf(file) -> str:
    """Extract text from a PDF file."""
    try:
        pdf = PdfReader(file)
        text = []
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text.append(page_text)
        return "\n".join(text).strip()
    except Exception:
        return ""


def extract_text_from_docx(file) -> str:
    """Extract text from a DOCX file."""
    try:
        file_bytes = BytesIO(file.read())
        doc = Document(file_bytes)
        text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
        return text.strip()
    except Exception:
        return ""


def extract_text_from_txt(file) -> str:
    """Extract text from a TXT file."""
    try:
        return file.read().decode("utf-8").strip()
    except UnicodeDecodeError:
        try:
            file.seek(0)
            return file.read().decode("latin-1").strip()
        except Exception:
            return ""
    except Exception:
        return ""


def extract_resume_text(uploaded_file) -> str:
    """Extract text depending on uploaded file type."""
    if uploaded_file is None:
        return ""

    filename = uploaded_file.name.lower()

    if filename.endswith(".pdf"):
        return extract_text_from_pdf(uploaded_file)
    elif filename.endswith(".docx"):
        uploaded_file.seek(0)
        return extract_text_from_docx(uploaded_file)
    elif filename.endswith(".txt"):
        uploaded_file.seek(0)
        return extract_text_from_txt(uploaded_file)
    else:
        return ""


def analyze_match(resume_text: str, job_description_text: str):
    """
    Compare resume text and job description text with simple keyword overlap.
    Returns:
        match_score (float),
        matching_keywords (set),
        missing_keywords (set)
    """
    resume_clean = normalize_text(resume_text)
    jd_clean = normalize_text(job_description_text)

    resume_keywords = tokenize_text(resume_clean)
    jd_keywords = tokenize_text(jd_clean)

    if not jd_keywords:
        return 0.0, set(), set()

    matching_keywords = resume_keywords.intersection(jd_keywords)
    missing_keywords = jd_keywords - resume_keywords

    match_score = (len(matching_keywords) / len(jd_keywords)) * 100
    return round(match_score, 2), matching_keywords, missing_keywords


def save_application(company, role, status, date_applied, match_score):
    """Save one application row to CSV."""
    ensure_csv_exists()

    new_row = pd.DataFrame([{
        "Company": company,
        "Role": role,
        "Status": status,
        "Date Applied": str(date_applied),
        "Match Score": round(float(match_score), 2)
    }])

    if os.path.exists(CSV_FILE):
        existing_df = pd.read_csv(CSV_FILE)
        updated_df = pd.concat([existing_df, new_row], ignore_index=True)
    else:
        updated_df = new_row

    updated_df.to_csv(CSV_FILE, index=False)


def load_applications() -> pd.DataFrame:
    """Load saved applications safely."""
    ensure_csv_exists()
    try:
        df = pd.read_csv(CSV_FILE)
    except Exception:
        df = pd.DataFrame(columns=REQUIRED_COLUMNS)

    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    # Clean numeric/date fields
    df["Match Score"] = pd.to_numeric(df["Match Score"], errors="coerce").fillna(0)
    df["Date Applied"] = pd.to_datetime(df["Date Applied"], errors="coerce")
    return df


def get_fit_label(score: float) -> str:
    """Return a label based on match score."""
    if score > STRONG_MATCH_THRESHOLD:
        return "High"
    elif score > DECENT_MATCH_THRESHOLD:
        return "Medium"
    return "Low"


def render_skill_tags(skills, tag_class):
    """Display skills as pill tags."""
    if not skills:
        st.write("None")
        return

    html = ""
    for skill in sorted(list(skills))[:MAX_KEYWORDS_DISPLAY]:
        html += f"<span class='{tag_class}'>{skill}</span>"
    st.markdown(html, unsafe_allow_html=True)


def render_match_results():
    """Render match analysis results."""
    if "match_score" not in st.session_state:
        return

    match_score = st.session_state["match_score"]
    matching_keywords = st.session_state["matching_keywords"]
    missing_keywords = st.session_state["missing_keywords"]

    with st.container(border=True):
        st.subheader("📊 Match Results")

        c1, c2, c3 = st.columns(3)
        c1.metric("Match Score", f"{match_score:.2f}%")
        c2.metric("Matched Skills", len(matching_keywords))
        c3.metric("Missing Skills", len(missing_keywords))

        st.progress(min(int(match_score), 100))

        st.markdown("### Resume Fit")
        fit_label = get_fit_label(match_score)
        if fit_label == "High":
            st.success("Strong match. Your resume looks well aligned with this role.")
        elif fit_label == "Medium":
            st.warning("Decent match. You meet some requirements, but there are noticeable gaps.")
        else:
            st.error("Low match. Your resume needs stronger alignment for this position.")

        left, right = st.columns(2)

        with left:
            st.markdown("### ✅ Matching Skills")
            render_skill_tags(matching_keywords, "skill-tag-match")

        with right:
            st.markdown("### ⚠️ Missing Skills")
            render_skill_tags(missing_keywords, "skill-tag-missing")


def render_saved_applications_dashboard():
    """Render the applications dashboard."""
    df = load_applications()

    if df.empty:
        st.info("No applications saved yet.")
        return

    st.subheader("📁 Saved Applications Dashboard")

    total_apps = len(df)
    applied_count = (df["Status"] == "Applied").sum()
    interview_count = (df["Status"] == "Interview").sum()
    offer_count = (df["Status"] == "Offer").sum()
    avg_match = df["Match Score"].mean() if total_apps > 0 else 0

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total", total_apps)
    m2.metric("Applied", int(applied_count))
    m3.metric("Interviews", int(interview_count))
    m4.metric("Offers", int(offer_count))
    m5.metric("Avg Match", f"{avg_match:.1f}%")

    left, right = st.columns([1, 2])

    with left:
        with st.container(border=True):
            st.markdown("### Filters")

            status_options = ["All"] + sorted(df["Status"].dropna().astype(str).unique().tolist())
            status_filter = st.selectbox("Filter by Status", status_options)

            company_options = ["All"] + sorted(df["Company"].dropna().astype(str).unique().tolist())
            company_filter = st.selectbox("Filter by Company", company_options)

            sort_option = st.selectbox(
                "Sort By",
                ["Match Score (High to Low)", "Date Applied (Newest First)", "Company (A-Z)"]
            )

    with right:
        filtered_df = df.copy()

        if status_filter != "All":
            filtered_df = filtered_df[filtered_df["Status"] == status_filter]

        if company_filter != "All":
            filtered_df = filtered_df[filtered_df["Company"] == company_filter]

        if sort_option == "Match Score (High to Low)":
            filtered_df = filtered_df.sort_values(by="Match Score", ascending=False)
        elif sort_option == "Date Applied (Newest First)":
            filtered_df = filtered_df.sort_values(by="Date Applied", ascending=False)
        else:
            filtered_df = filtered_df.sort_values(by="Company", ascending=True)

        st.markdown("### Application Records")

        display_df = filtered_df.copy()
        display_df["Date Applied"] = display_df["Date Applied"].dt.strftime("%Y-%m-%d")
        display_df["Date Applied"] = display_df["Date Applied"].fillna("")

        st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.markdown("### Status Overview")
    status_counts = df["Status"].value_counts()
    st.bar_chart(status_counts)


# =========================
# MAIN UI
# =========================
ensure_csv_exists()

st.markdown("<div class='main-title'>📌 Smart Internship Tracker</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='subtext'>Analyze how well your resume matches a job description and track your internship applications in one place.</div>",
    unsafe_allow_html=True
)

left_col, right_col = st.columns([1, 1], gap="large")

with left_col:
    with st.container(border=True):
        st.subheader("1) Resume + Job Input")

        uploaded_file = st.file_uploader(
            "Upload Resume",
            type=["pdf", "docx", "txt"],
            help="Supported formats: PDF, DOCX, TXT"
        )

        job_description_text = st.text_area(
            "Paste Job Description",
            height=220,
            placeholder="Paste the internship/job description here..."
        )

        st.markdown("<div class='small-muted'>The app compares keywords from your resume and the job description.</div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.subheader("2) Application Details")

        company_name = st.text_input("Company Name", placeholder="e.g. Google")
        role_title = st.text_input("Role Title", placeholder="e.g. Software Engineering Intern")
        application_status = st.selectbox(
            "Application Status",
            ["Applied", "Interview", "Offer", "Rejected", "Wishlist"]
        )
        date_applied = st.date_input("Date Applied", value=date.today())

        analyze_clicked = st.button("Analyze Match", use_container_width=True)

        resume_text = ""
        if uploaded_file is not None:
            uploaded_file.seek(0)
            resume_text = extract_resume_text(uploaded_file)

        if analyze_clicked:
            if not uploaded_file:
                st.warning("Please upload a resume file first.")
            elif not resume_text.strip():
                st.warning("Could not extract text from the uploaded resume.")
            elif not job_description_text.strip():
                st.warning("Please paste a job description.")
            else:
                match_score, matching_keywords, missing_keywords = analyze_match(
                    resume_text,
                    job_description_text
                )

                st.session_state["match_score"] = match_score
                st.session_state["matching_keywords"] = matching_keywords
                st.session_state["missing_keywords"] = missing_keywords

                st.success("Analysis complete.")

        save_clicked = st.button("Save Application", use_container_width=True)

        if save_clicked:
            if "match_score" not in st.session_state:
                st.warning("Please analyze the match before saving the application.")
            elif not company_name.strip() or not role_title.strip():
                st.warning("Please enter both Company Name and Role Title.")
            else:
                save_application(
                    company_name.strip(),
                    role_title.strip(),
                    application_status,
                    date_applied,
                    st.session_state["match_score"]
                )
                st.success("Application saved successfully.")

with right_col:
    render_match_results()

st.markdown("---")
render_saved_applications_dashboard()

st.markdown("""
<style>
.block-container {
    padding-top: 2.5rem;
}
</style>
""", unsafe_allow_html=True)