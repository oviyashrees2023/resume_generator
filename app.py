# app.py
from flask import Flask, render_template, request
import io
from datetime import datetime, timezone, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import boto3

app = Flask(__name__)

# ====== EDIT THESE AWS DETAILS (VERY IMPORTANT) ======
# Replace the values below with your IAM user's keys and your bucket name
AWS_ACCESS_KEY_ID = "write_your_access_key_here"
AWS_SECRET_ACCESS_KEY = "write_your_secret_key_here"
AWS_REGION = "us-east-1"                # change region if your bucket is in another region
S3_BUCKET = "resume-generator-demo"
# =====================================================

# Create an S3 client using explicit credentials (simple for demo)
s3 = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)


def create_pdf_bytes(data: dict) -> io.BytesIO:
    """Generate a PDF in-memory (ReportLab) and return BytesIO."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    # Simple, neat layout
    left = 50
    y = height - 70
    c.setFont("Helvetica-Bold", 20)
    c.drawString(left, y, data.get("full_name", ""))
    y -= 30

    c.setFont("Helvetica", 11)
    contact = f"Email: {data.get('email','')} | Phone: {data.get('phone','')}"
    c.drawString(left, y, contact)
    y -= 24

    c.setFont("Helvetica-Bold", 13)
    c.drawString(left, y, "Career Objective")
    y -= 16
    c.setFont("Helvetica", 11)
    for line in split_text(data.get("objective", ""), 85):
        c.drawString(left, y, line); y -= 14

    y -= 8
    c.setFont("Helvetica-Bold", 13)
    c.drawString(left, y, "Education")
    y -= 16
    c.setFont("Helvetica", 11)
    edu = f"{data.get('degree','')} — {data.get('institution','')} ({data.get('grad_year','')})  {data.get('cgpa','')}"
    for line in split_text(edu, 85):
        c.drawString(left, y, line); y -= 14

    y -= 8
    c.setFont("Helvetica-Bold", 13)
    c.drawString(left, y, "Skills")
    y -= 16
    c.setFont("Helvetica", 11)
    for line in split_text(data.get("skills", ""), 85):
        c.drawString(left, y, line); y -= 14

    y -= 8
    c.setFont("Helvetica-Bold", 13)
    c.drawString(left, y, "Projects / Experience")
    y -= 16
    c.setFont("Helvetica", 11)
    for line in split_text(data.get("projects", ""), 85):
        c.drawString(left, y, line); y -= 14

    # Footer: generated date
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(left, 30, f"Generated: {datetime.now(timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M %Z')}")
    c.showPage()
    c.save()

    buf.seek(0)
    return buf


def split_text(text: str, max_chars: int):
    """Simple helper to split long text to fit PDF width (by characters)."""
    if not text:
        return []
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        if len(cur) + 1 + len(w) <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    # collect form fields
    data = {
        "full_name": request.form.get("full_name", "").strip(),
        "email": request.form.get("email", "").strip(),
        "phone": request.form.get("phone", "").strip(),
        "objective": request.form.get("objective", "").strip(),
        "degree": request.form.get("degree", "").strip(),
        "institution": request.form.get("institution", "").strip(),
        "grad_year": request.form.get("grad_year", "").strip(),
        "cgpa": request.form.get("cgpa", "").strip(),
        "skills": request.form.get("skills", "").strip(),
        "projects": request.form.get("projects", "").strip()
    }

    # create pdf in memory
    pdf_buffer = create_pdf_bytes(data)
    filename = f"{data['full_name'].replace(' ','_')}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.pdf"

    try:
        # Upload in memory buffer to S3
        s3.upload_fileobj(pdf_buffer, S3_BUCKET, filename)
    except Exception as e:
        return f"<h3>Upload failed:</h3><pre>{str(e)}</pre>"

    # Generate a presigned URL valid for 1 hour (3600 seconds)
    try:
        url = s3.generate_presigned_url(
            ClientMethod='get_object',
            Params={'Bucket': S3_BUCKET, 'Key': filename},
            ExpiresIn=3600
        )
    except Exception as e:
        return f"<h3>Could not create download link:</h3><pre>{str(e)}</pre>"

    return render_template("result.html", url=url, filename=filename)


if __name__ == "__main__":
    # quick sanity check to help users who forget to edit the top values
    if ("REPLACE_WITH_YOUR" in (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, S3_BUCKET)):
        print("ERROR: Please edit app.py and set your AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and S3_BUCKET values (top of file).")
        print("Then run: python app.py")
    else:
        app.run(debug=True)
