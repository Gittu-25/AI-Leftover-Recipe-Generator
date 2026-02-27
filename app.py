import os
import requests
from flask import Flask, render_template, request, redirect, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
load_dotenv()

# --------------------
# FLASK APP CONFIG
# --------------------
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "fallback-secret-for-dev")

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# --------------------
# USER MODEL
# --------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

# --------------------
# CREATE DATABASE
# --------------------
with app.app_context():
    db.create_all()

# --------------------
# HOME ROUTE
# --------------------
@app.route("/")
def home():
    if "user" in session:
        return render_template("index.html")
    return redirect("/login")

# --------------------
# SIGNUP ROUTE
# --------------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return "Username already exists!"

        hashed_password = generate_password_hash(password)

        new_user = User(username=username, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()

        return redirect("/login")

    return render_template("signup.html")

# --------------------
# LOGIN ROUTE
# --------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session["user"] = username
            return redirect("/")
        else:
            return "Invalid Credentials!"

    return render_template("login.html")

# --------------------
# LOGOUT ROUTE
# --------------------
@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")

# --------------------
# GENERATE RECIPE ROUTE
# --------------------
@app.route("/generate", methods=["POST"])
def generate():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        data = request.get_json()
        ingredients = data.get("ingredients")
        cuisine = data.get("cuisine")

        if not ingredients or not cuisine:
            return jsonify({"error": "Missing data"}), 400

        # Retrieve the API key properly from your environment variables
        GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
        if not GEMINI_API_KEY:
             return jsonify({"error": "API key not configured."}), 500

        prompt = f"""
        Create a detailed {cuisine} recipe using the following ingredients:
        {ingredients}

        Include:
        - Recipe Name
        - Ingredients List
        - Step-by-step Cooking Instructions
        """
        
        # 1. Correct Endpoint (passing the API key in the URL)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        
        # 2. Correct Payload Structure
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.7,

            }
        }
        
        headers = {'Content-Type': 'application/json'}

        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status() # This will raise an error if the request fails
        
        # 3. Correctly parse the Gemini response structure
        response_data = response.json()
        try:
            recipe_text = response_data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            recipe_text = "Failed to parse the recipe from the AI response."

        return jsonify({"recipe": recipe_text})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --------------------
# RUN APP
# --------------------
if __name__ == "__main__":
    app.run(debug=True)