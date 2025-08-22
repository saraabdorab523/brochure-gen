# app.py
import os
from flask import Flask, render_template_string, request
from dotenv import load_dotenv
from markdown2 import markdown
from main import create_brochure

load_dotenv(override=True)
app = Flask(__name__)

BASE = """
<!doctype html><meta charset="utf-8"><title>AI Brochure</title>
<style>
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;margin:40px}
.card{max-width:720px;margin:0 auto;padding:24px;border:1px solid #eee;border-radius:16px;box-shadow:0 6px 24px rgba(0,0,0,.06)}
label{display:block;margin-top:12px;font-weight:600}
input{width:100%;padding:12px;border:1px solid #ddd;border-radius:10px;margin-top:6px}
button,.btn{margin-top:18px;padding:12px 16px;border:none;border-radius:10px;cursor:pointer;display:inline-block;text-decoration:none}
.primary{background:#4f46e5;color:#fff}
article{border:1px solid #eee;border-radius:16px;padding:24px;box-shadow:0 6px 24px rgba(0,0,0,.06)}
</style>
"""

INDEX = BASE + """
<div class="card">
  <h1>AI-Powered Brochure Generator</h1>
  <form method="POST">
    <label>Company Name</label>
    <input name="company" placeholder="e.g., Stripe" required>
    <label>Company Website URL</label>
    <input name="url" placeholder="e.g., https://stripe.com" required>
    <button class="primary" type="submit">Generate Brochure</button>
  </form>
  {% if error %}<p style="color:#b91c1c">{{ error }}</p>{% endif %}
</div>
"""

RESULT = BASE + """
<div class="card" style="margin-bottom:20px;">
  <a class="btn" href="/">← Back</a>
  <a class="btn primary" href="javascript:window.print()">Print / Save as PDF</a>
</div>
<article>{{ html|safe }}</article>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        company = (request.form.get("company") or "").strip() or "Unknown Company"
        url = (request.form.get("url") or "").strip()
        if url and not url.startswith(("http://", "https://")):
            url = "https://" + url
        if not url:
            return render_template_string(INDEX, error="Please enter a valid URL.")
        try:
            md = create_brochure(company, url)
            html = markdown(md or "")
            return render_template_string(RESULT, html=html)
        except Exception as e:
            return render_template_string(INDEX, error=f"Error: {e}")
    return render_template_string(INDEX, error=None)


if __name__ == "__main__":
    import os
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=True
    )