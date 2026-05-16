from pymongo import MongoClient
import certifi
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
import os
import uuid
import google.generativeai as genai
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
from datetime import datetime
from email.mime.multipart import MIMEMultipart
load_dotenv()
import requests
from flask import Flask, jsonify
from pymongo import MongoClient
from datetime import datetime
from collections import defaultdict
MONGO_URI = os.getenv("MONGO_URI")

client = MongoClient(MONGO_URI, tlsCAFile=certifi.where())
print(client.list_database_names())
