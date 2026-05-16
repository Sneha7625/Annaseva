from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from pymongo import MongoClient
import os
from dotenv import load_dotenv
import os
import html
from flask import Flask, render_template 
from flask import Flask, request, jsonify, send_from_directory
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_cors import CORS
from pymongo import MongoClient
from bson import ObjectId
from email.header import Header
import os
import uuid
import google.generativeai as genai
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta
from flask_socketio import SocketIO # type: ignore
from email.mime.multipart import MIMEMultipart
load_dotenv()
import requests
from flask import Flask, jsonify
from pymongo import MongoClient
from datetime import datetime
from collections import defaultdict
from pymongo import MongoClient
from datetime import timezone
from flask_mail import Mail, Message # type: ignore

# Load environment variables
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Use valid model name
model = genai.GenerativeModel("gemini-1.5-flash")

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

CORS(app)  # Allow cross-origin requests from your frontend
# JWT Configuration
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'fallback_secret_key')
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# MongoDB connection
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)

# Database name (you can choose any name, e.g., annaseva)
db =client["annaseva"]

# Collections 
users_collection = db.users
forms_collection=db.form
events_collection=db.events
usage_collection=db.usage
recipes_collection=db.recipes

# Create a new volunteers collection
volunteers_collection = db.volunteers
# USER AUTHENTICATION
@app.route('/signup', methods=['POST'])
def signup():
    data = request.get_json()
    name, email, password = data.get("name"), data.get("email"), data.get("password")
    address = data.get("address")
    phone = data.get("phone")
    if not name or not email or not password:
        return jsonify({"error": "Missing required fields"}), 400

    if users_collection.find_one({"email": email}):
        return jsonify({"error": "Email already registered"}), 409

    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    users_collection.insert_one ({
        "name": name,
        "email": email,
        "password": hashed_password,
        "address": address,
        "phone": phone
    })

    access_token = create_access_token(identity=email)

    return jsonify({
        "message": "Signup successful!",
        "token": access_token,
        "name": name
    }), 201

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    email, password = data.get("email"), data.get("password")
    if not email or not password:
        return jsonify({"error": "Missing email or password"}), 400
    user = users_collection.find_one({"email": email})
    if user and bcrypt.check_password_hash(user["password"], password):
        access_token = create_access_token(identity=user["email"])
        return jsonify({"token": access_token, "message": "Login successful!", "name": user["name"]}), 200
    
     # Check in volunteers collection if not found in users
    volunteer = volunteers_collection.find_one({"email": email})
    if volunteer and bcrypt.check_password_hash(volunteer['password'], password):
        access_token = create_access_token(identity=email)
        return jsonify({
            "message": "Login successful",
            "token": access_token,
            "fullname": volunteer['fullname'],
            "role": volunteer.get('role', 'volunteer')
        }), 200
    return jsonify({"error": "Invalid credentials"}), 401

@app.route('/protected', methods=['GET'])
@jwt_required()
def protected():
    return jsonify({"message": f"Hello, {get_jwt_identity()}"}), 200


@app.route('/process_form', methods=['POST'])
def process_form():
    try:
        data = request.json

        # Extract form fields
        food_name = data.get('food_name')
        food_category = data.get('food_category')
        quantity = data.get('quantity')
        quantity_unit = data.get('quantity_unit')
        freshness = data.get('freshness')
        allergens = data.get('allergens')
        expiry = data.get('expiry')
        location = data.get('location')
        contact_method = data.get('contact_method')
        contact_detail = data.get('contact_detail')

        # Insert into MongoDB
        form_doc = {
            "Food name": food_name,
            "Food category": food_category,
            "quantity": quantity,
            "quantity unit": quantity_unit,
            "freshness": freshness,
            "allergic info": allergens,
            "expiry": expiry,
            "location": location,
            "Contact Method": contact_method,
            "Contact details": contact_detail,
             "deleted": "no",  # initially not deleted
            "createdAt": datetime.now(timezone.utc)
        }
        forms_collection.insert_one(form_doc)

        # --- Email Notifications to Volunteers ---
        volunteers = volunteers_collection.find({}, {"email": 1, "fullname": 1})
        recipient_emails = [v.get("email") for v in volunteers if v.get("email")]

        if recipient_emails:
            SENDER_EMAIL = os.getenv("SENDER_EMAIL")
            SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")

            if not SENDER_EMAIL or not SENDER_PASSWORD:
                print("❌ Missing email credentials in environment variables")
            else:
                subject = f"🍲 New Food Surplus Available: {food_name}"
                email_body = f"""
Hello Volunteer,

A new food surplus has been reported on AnnaSeva:

🍴 Food Name: {food_name}
📂 Category: {food_category}
⚖️ Quantity: {quantity} {quantity_unit}
🌱 Freshness: {freshness}
⚠️ Allergens: {allergens if allergens else 'None'}
📅 Expiry: {expiry}
📍 Location: {location}

📞 Contact Method: {contact_method}
📬 Contact Details: {contact_detail}

Please reach out if you are available to help redistribute this food.

Regards,  
AnnaSeva Team
"""

                # Send email once per volunteer
                with smtplib.SMTP("smtp.gmail.com", 587) as server:
                    server.starttls()
                    server.login(SENDER_EMAIL, SENDER_PASSWORD)

                    for recipient in recipient_emails:
                        try:
                            msg = MIMEMultipart()
                            msg["From"] = SENDER_EMAIL
                            msg["To"] = recipient
                            msg["Subject"] = str(Header(subject, "utf-8"))
                            msg.attach(MIMEText(email_body, "plain", "utf-8"))

                            server.send_message(msg)
                            print(f"✅ Email sent to {recipient}")
                        except Exception as e:
                            print(f"❌ Failed sending to {recipient}: {e}")

        # ---- Gemini AI analysis (your existing part) ----
        prompt = f"""
        You are a food safety assistant. Based on the following details:
        - Food Name: {food_name}
        - Category: {food_category}
        - Quantity: {quantity} {quantity_unit}
        - Freshness: {freshness}
        - Allergens: {allergens if allergens else 'None'}
        - Best Before: {expiry}
        - Location: {location}
        - Contact Method: {contact_method} ({contact_detail})

        Provide:
        1. Safe consumption time frame (in hours or days)
        2. Packaging guidelines
        3. Expiry & Best Before advice
        4. Reuse or preservation suggestions

        Return it as paragraphs and points nicely divided into different sentences.
        """

        response = model.generate_content([prompt])

        ai_text = "No analysis generated."
        if hasattr(response, "text") and response.text:
            ai_text = response.text
        else:
            try:
                ai_text = response.candidates[0].content.parts[0].text
            except:
                pass

        safe_text = html.escape(ai_text).replace("\n\n", "<br><br>").replace("\n", "<br>")

        return jsonify({"analysis": safe_text}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/subscribe", methods=["POST"])
def subscribe():
    data = request.get_json()
    subscriber_email = data.get("email")

    if not subscriber_email:
        return jsonify({"error": "Email is required"}), 400
    SENDER_EMAIL = "anna.seva.for.you@gmail.com"
    SENDER_PASSWORD = "ngrg ahsb sisa tmko"  # Use Gmail App Password
    RECEIVER_EMAIL = "anna.seva.for.you@gmail.com"
   
    if not subscriber_email:
        return jsonify({"error": "Email is required"}), 400

    try:
        # --- Email to yourself ---
        msg_to_owner = MIMEMultipart()
        msg_to_owner['From'] = SENDER_EMAIL
        msg_to_owner['To'] = SENDER_EMAIL
        msg_to_owner['Subject'] = "New Newsletter Subscription"
        body_owner = f"New subscriber email: {subscriber_email}"
        msg_to_owner.attach(MIMEText(body_owner, 'plain'))

        # --- Email to subscriber ---
        msg_to_subscriber = MIMEMultipart()
        msg_to_subscriber['From'] = SENDER_EMAIL
        msg_to_subscriber['To'] = subscriber_email
        msg_to_subscriber['Subject'] = "Subscription Confirmed!"
        body_subscriber = f"Hello!\n\nThank you for subscribing to AnnaSeva newsletter. You'll now receive updates on recipes, events, and more."
        msg_to_subscriber.attach(MIMEText(body_subscriber, 'plain'))

        # Connect to Gmail SMTP server
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)

        # Send emails
        server.send_message(msg_to_owner)
        server.send_message(msg_to_subscriber)

        server.quit()

        return jsonify({"message": "Subscription successful! Confirmation email sent."}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@app.route("/send-message", methods=["POST"])
def send_message():
    try:
        name = request.form.get("name")
        email = request.form.get("email")
        message = request.form.get("message")
        ip = request.remote_addr  # capture client IP
        time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if not name or not email or not message:
            raise ValueError("Name, email, and message are required.")
        SENDER_EMAIL="anna.seva.for.you@gmail.com"
        SENDER_PASSWORD="ngrg ahsb sisa tmko"
        log_message = f"""
========================================
🕒 Time: {time}
🌐 IP: {ip}
👤 Name: {name}
📧 Email: {email}
📝 Message:
{message}
========================================
"""
        app.logger.info(log_message)

        # Send email as before (with UTF-8 encoding)
        msg_body = f"""
📬 New message from AnnaSeva Contact Form:

👤 Name: {name}
📧 Email: {email}
🌐 IP Address: {ip}
📝 Message:
{message}
"""
        sender_email = "anna.seva.for.you@gmail.com"
        receiver_email = "anna.seva.for.you@gmail.com"
        app_password = "ngrg ahsb sisa tmko"  # normal spaces

        msg = MIMEText(msg_body, "plain", "utf-8")
        msg["Subject"] = "New Contact Message"
        msg["From"] = sender_email
        msg["To"] = receiver_email

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, app_password)
            server.send_message(msg)

        app.logger.info("✅ Message sent successfully!")
        return jsonify({"message": "✅ Message sent successfully!"}), 200
    
    except Exception as e:
        app.logger.error(f"❌ Error sending message: {e}")
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500
@app.route("/create_event", methods=["POST", "OPTIONS"])
def create_event():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200

    data = request.get_json()

    # Extract fields with fallbacks
    title = data.get("title", "No Title")
    description = data.get("description", "No Description")
    date_str = data.get("date") or (data.get("start", "").split("T")[0] if data.get("start") else None)
    start_time = data.get("start", "N/A")
    end_time = data.get("end", "N/A")

    # Validate required fields
    if not (title and description and date_str):
        return jsonify({"error": "Title, description, and date are required"}), 400

    try:
        # Validate date format
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    # Event object
    event = {
        "title": title,
        "description": description,
        "date": date_str,   # store as string (ISO format is safer for frontend use)
        "start": start_time,
        "end": end_time,
        "backgroundColor": data.get("backgroundColor"),
        "borderColor": data.get("borderColor")
    }

    # Insert into MongoDB
    result = events_collection.insert_one(event)
    event["_id"] = str(result.inserted_id)

    # Notify clients via SocketIO
    socketio.emit("new_event", {
        "title": title,
        "description": description,
        "start": start_time,
        "end": end_time
    })

    # --- Email notifications ---
    try:
        volunteers = volunteers_collection.find({}, {"email": 1, "fullname": 1})
        recipient_emails = [v.get("email") for v in volunteers if v.get("email")]

        if recipient_emails:
            SENDER_EMAIL = os.getenv("SENDER_EMAIL")
            SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")

            if not SENDER_EMAIL or not SENDER_PASSWORD:
                print("❌ Missing email credentials in environment variables")
            else:
                subject = f"📅 New Event Added: {title}"
                email_body = f"""
Hello!

A new event has been added on AnnaSeva:

📌 Title: {title}
📝 Description: {description}
📅 Date: {date_str}
⏰ Start: {start_time}
⏰ End: {end_time}

Regards,
AnnaSeva Team
"""

                # Create SMTP connection once
                with smtplib.SMTP("smtp.gmail.com", 587) as server:
                    server.starttls()
                    server.login(SENDER_EMAIL, SENDER_PASSWORD)

                    for recipient_email in recipient_emails:
                        try:
                            msg = MIMEMultipart()
                            msg["From"] = SENDER_EMAIL
                            msg["To"] = recipient_email
                            msg["Subject"] = str(Header(subject, "utf-8"))
                            msg.attach(MIMEText(email_body, "plain", "utf-8"))

                            server.send_message(msg)
                            print(f"✅ Email sent to {recipient_email}")
                        except Exception as e:
                            print(f"❌ Failed sending to {recipient_email}: {e}")

    except Exception as e:
        print("❌ Notification Error:", e)

    return jsonify({"message": "Event added successfully", "event_id": event["_id"]}), 201

@app.route("/events", methods=["GET"])
def get_events():
    events = events_collection.find().sort("date", 1)
    event_list = []

    for event in events:
        # Convert ObjectId to string
        event["_id"] = str(event["_id"])

        # Convert datetime fields to string (if any)
        for key, value in event.items():
            if isinstance(value, datetime):
                event[key] = value.strftime("%Y-%m-%d %H:%M:%S")

        event_list.append(event)

    return jsonify(event_list), 200

@app.route("/usage", methods=["POST"])
def add_food_usage():
    try:
        data = request.json

        # Validate required fields
        required_fields = ["foodReusedAmount", "reuseDate", "reuseLocation", "venueType", "reuseMethod"]
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({"error": f"Missing field: {field}"}), 400

        # Convert date string to datetime object if needed
        try:
            reuse_date = datetime.strptime(data["reuseDate"], "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format, expected YYYY-MM-DD"}), 400

        # Prepare the document
        usage_doc = {
            "foodReusedAmount": data["foodReusedAmount"],
            "reuseDate": reuse_date,
            "reuseLocation": data["reuseLocation"],
            "venueType": data["venueType"],
            "reuseMethod": data["reuseMethod"],
            "collectionDetails": data.get("collectionDetails", ""),
            "additionalNotes": data.get("additionalNotes", ""),
            "createdAt": datetime.now(timezone.utc)
        }

        # Insert into MongoDB
        result = usage_collection.insert_one(usage_doc)

        return jsonify({
            "message": "Food usage data saved successfully",
            "id": str(result.inserted_id)
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

from flask import Flask, jsonify
from datetime import datetime
from bson.objectid import ObjectId
from pymongo import MongoClient
from datetime import datetime, timedelta
from flask import jsonify
from datetime import datetime, timedelta
@app.route("/analytics", methods=["GET"])
def analytics():
    try:
        # Constants
        CARBON_FACTOR = 2.5
        WATER_FACTOR = 800
        SERVING_SIZE = 0.5  # kg per person

        today = datetime.now(timezone.utc).date()
        start_of_week = today - timedelta(days=today.weekday())  # Monday as start
        start_of_month = today.replace(day=1)

        # Convert to datetime for MongoDB queries
        today_start = datetime(today.year, today.month, today.day)
        week_start = datetime(start_of_week.year, start_of_week.month, start_of_week.day)
        month_start = datetime(start_of_month.year, start_of_month.month, start_of_month.day)

        def safe_float(val):
            try:
                # remove any non-numeric and non-dot characters
                cleaned = "".join(ch for ch in str(val) if ch.isdigit() or ch == ".")
                return float(cleaned) if cleaned else 0.0
            except:
                return 0.0

        # Daily total
        daily_total = sum(
            safe_float(u["foodReusedAmount"])
            for u in usage_collection.find({"reuseDate": {"$gte": today_start}})
        )

        # Weekly total
        weekly_total = sum(
            safe_float(u["foodReusedAmount"])
            for u in usage_collection.find({"reuseDate": {"$gte": week_start}})
        )

        # Monthly total
        monthly_total = sum(
            safe_float(u["foodReusedAmount"])
            for u in usage_collection.find({"reuseDate": {"$gte": month_start}})
        )

        # Impact (calculated from monthly total only)
        carbon_saved = monthly_total * CARBON_FACTOR
        water_saved = monthly_total * WATER_FACTOR
        people_served = monthly_total / SERVING_SIZE if SERVING_SIZE > 0 else 0

        return jsonify({
            "foodSaved": {
                "daily": round(daily_total, 2),
                "weekly": round(weekly_total, 2),
                "monthly": round(monthly_total, 2)
            },
            "carbonSaved": round(carbon_saved, 2),
            "waterSaved": round(water_saved, 2),
            "peopleServed": int(people_served)
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Folder to store uploaded recipe images
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ------------------- Submit a Recipe -------------------
@app.route('/submit_recipe', methods=['POST'])
def submit_recipe():
    try:
        name = request.form.get('name')
        title = request.form.get('title')
        cuisine = request.form.get('cuisine')
        cooking_time = request.form.get('cooking_time')
        servings = request.form.get('servings')
        instructions = request.form.get('instructions')
        photos = request.files.getlist('photos')

        if not name or not title or not instructions:
            return jsonify({"error": "Name, title, and instructions are required"}), 400

        # Save photos and collect full URLs
        photo_urls = []
        for photo in photos:
            if photo and allowed_file(photo.filename):
                filename = secure_filename(f"{uuid.uuid4()}_{photo.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                photo.save(filepath)
                # Use full URL for frontend
                full_url = request.host_url.rstrip('/') + '/uploads/' + filename
                photo_urls.append(full_url)

        recipe_doc = {
            "name": name,
            "title": title,
            "cuisine": cuisine,
            "cooking_time": cooking_time,
            "servings": servings,
            "instructions": instructions,
            "photos": photo_urls,
            "createdAt": datetime.now(timezone.utc)
        }

        result = recipes_collection.insert_one(recipe_doc)

        return jsonify({
            "message": "Recipe submitted successfully!",
            "recipe_id": str(result.inserted_id),
            "photos": photo_urls  # return all image URLs
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ------------------- Get All Recipes -------------------
@app.route('/recipes', methods=['GET'])
def get_recipes():
    try:
        recipes = list(recipes_collection.find().sort("createdAt", -1))
        for r in recipes:
            r["_id"] = str(r["_id"])
            # convert photo URLs if needed
            r["photos"] = r.get("photos", [])
        return jsonify(recipes), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ------------------- Serve Recipe Images -------------------
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/profile', methods=['GET'])
@jwt_required()
def profile():
    current_user = get_jwt_identity()

    # Try finding in users collection
    user = users_collection.find_one({"email": current_user}, {"password": 0})
    if user:
        user['_id'] = str(user['_id'])
        return jsonify(user), 200

    # If not found, check in volunteers collection
    volunteer = volunteers_collection.find_one({"email": current_user}, {"password": 0})
    if volunteer:
        volunteer['_id'] = str(volunteer['_id'])
        return jsonify(volunteer), 200

    return jsonify({"error": "User not found"}), 404


@app.route('/register', methods=['POST'])
def register_volunteer():
    try:
        data = request.get_json()

        fullname = data.get("fullname")
        email = data.get("email")
        phone = data.get("phone")
        password = data.get("password")
        role = data.get("role")

        # Extra fields
        ngo_name = data.get("ngoName")
        ngo_reg = data.get("ngoReg")
        skills = data.get("skills")
        availability = data.get("availability")
        college_name = data.get("collegeName")
        department = data.get("department")
        hotel_name = data.get("hotelName")
        post = data.get("post")

        # Validate required fields
        if not fullname or not email or not phone or not password or not role:
            return jsonify({"error": "Missing required fields"}), 400

        # Check duplicates
        if volunteers_collection.find_one({"email": email}):
            return jsonify({"error": "Email already registered"}), 409
        if volunteers_collection.find_one({"phone": phone}):
            return jsonify({"error": "Phone already registered"}), 409

        # Hash password
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        # Insert into volunteers collection
        volunteer_doc = {
            "fullname": fullname,
            "email": email,
            "phone": phone,
            "password": hashed_password,
            "role": role,
            "ngoName": ngo_name,
            "ngoReg": ngo_reg,
            "skills": skills,
            "availability": availability,
            "collegeName": college_name,
            "department": department,
            "hotelName": hotel_name,
            "post": post,
            "createdAt": datetime.now(timezone.utc)
        }

        volunteers_collection.insert_one(volunteer_doc)

        # Generate token
        access_token = create_access_token(identity=email)

        return jsonify({
            "message": "Registration successful!",
            "token": access_token,
            "fullname": fullname,
            "role": role
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500
@app.route("/chatbot", methods=["POST"])
def chatbot():
    try:
        data = request.json
        user_message = data.get("message", "")

        if not user_message:
            return jsonify({"error": "Message is required"}), 400

        # Build a prompt for Gemini
        prompt = f"""
        You are SevaMitra, an assistant for AnnaSeva.
        The user said: "{user_message}"
        
        Respond politely and concisely, focusing on
        food donation, surplus management, safety tips,
        AnnaSeva platform help, and community support.
        """

        # Call Gemini
        response = model.generate_content([prompt])

        # Extract reply
        if hasattr(response, "text") and response.text:
            reply = response.text
        else:
            try:
                reply = response.candidates[0].content.parts[0].text
            except:
                reply = "Sorry, I couldn’t generate a response."

        return jsonify({"reply": reply}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
@app.route("/get_food_listings", methods=["GET"])
def get_food_listings():
    try:
        listings = list(forms_collection.find().sort("createdAt", -1))
        for l in listings:
            l["_id"] = str(l["_id"])
            # Convert expiry to timestamp for frontend timers
            if "expiry" in l:
                try:
                    # assuming expiry is stored as ISO string
                    dt = datetime.fromisoformat(l["expiry"])
                    l["expiryTime"] = int(dt.timestamp() * 1000)  # milliseconds
                except:
                    l["expiryTime"] = int(datetime.now().timestamp() * 1000)
            else:
                l["expiryTime"] = int(datetime.now().timestamp() * 1000)
        return jsonify(listings), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
@app.route("/update_deleted/<food_id>", methods=["PATCH"])
def update_deleted(food_id):
    try:
        data = request.get_json()
        deleted_status = data.get("deleted", "no")

        forms_collection.update_one(
            {"_id": ObjectId(food_id)},
            {"$set": {"deleted": deleted_status}}
        )
        return jsonify({"message": f"Deleted status updated to {deleted_status}"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    socketio.run(app, debug=True)

