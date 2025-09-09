import os
import base64
import json
import pickle
import datetime
import uuid
import time
import psycopg2
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from mistralai.client import MistralClient
from mistralai.models.chat_completion import ChatMessage
from werkzeug.middleware.proxy_fix import ProxyFix
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configuration
SCOPES = ['https://mail.google.com/']
TOKEN_FILE = 'token.pickle'
PORT = int(os.environ.get('PORT', 5000))  # Use environment variable or default to 5000
MISTRAL_API_KEY = os.environ.get('MISTRAL_API_KEY')
MISTRAL_MODEL = os.environ.get('MISTRAL_MODEL', "mistral-medium")  # Default to mistral-medium if not specified

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)
# Use secret key from environment variable if available, otherwise generate one
app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(24))

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# Database configuration
DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(DATABASE_URL)
        return conn
    except Exception as e:
        print(f"Database connection error: {e}")
        return None

# User class for Flask-Login
class User(UserMixin):
    def __init__(self, id, username, email, is_admin=False):
        self.id = id
        self.username = username
        self.email = email
        self.is_admin = is_admin

    @staticmethod
    def get(user_id):
        conn = get_db_connection()
        if conn:
            cur = conn.cursor()
            cur.execute("SELECT id, username, email, is_admin FROM users WHERE id = %s", (user_id,))
            user_data = cur.fetchone()
            cur.close()
            conn.close()
            if user_data:
                return User(user_data[0], user_data[1], user_data[2], user_data[3])
        return None

    @staticmethod
    def get_by_username(username):
        conn = get_db_connection()
        if conn:
            cur = conn.cursor()
            cur.execute("SELECT id, username, email, is_admin, password_hash FROM users WHERE username = %s", (username,))
            user_data = cur.fetchone()
            cur.close()
            conn.close()
            if user_data:
                return {
                    'id': user_data[0],
                    'username': user_data[1], 
                    'email': user_data[2],
                    'is_admin': user_data[3],
                    'password_hash': user_data[4]
                }
        return None

@login_manager.user_loader
def load_user(user_id):
    return User.get(user_id)

# Create a directory for session files
SESSION_DIR = 'session_data'
if not os.path.exists(SESSION_DIR):
    os.makedirs(SESSION_DIR)

# Initialize Mistral client
mistral_client = MistralClient(api_key=MISTRAL_API_KEY)

# Custom session handling for large data
def save_session_data(key, data):
    """Save large session data to a file instead of session cookie"""
    session_id = session.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())
        session['session_id'] = session_id

    filename = f"{SESSION_DIR}/{session_id}_{key}.pickle"
    
    with open(filename, 'wb') as f:
        pickle.dump(data, f)
    
    return True

def load_session_data(key):
    """Load large session data from file"""
    session_id = session.get('session_id')
    if not session_id:
        return None
    
    filename = f"{SESSION_DIR}/{session_id}_{key}.pickle"
    
    if not os.path.exists(filename):
        return None
    
    with open(filename, 'rb') as f:
        return pickle.load(f)

def clear_session_data(key=None):
    """Clear session data files"""
    session_id = session.get('session_id')
    if not session_id:
        return
    
    if key:
        # Delete specific key
        filename = f"{SESSION_DIR}/{session_id}_{key}.pickle"
        if os.path.exists(filename):
            os.remove(filename)
    else:
        # Delete all files for this session
        for f in os.listdir(SESSION_DIR):
            if f.startswith(f"{session_id}_"):
                os.remove(f"{SESSION_DIR}/{f}")

def load_classification_cache():
    """Load classification cache from file"""
    cache_file = f"{SESSION_DIR}/classification_cache.pickle"
    if os.path.exists(cache_file):
        try:
            with open(cache_file, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            print(f"Error loading classification cache: {e}")
    return {}

def save_classification_cache(cache):
    """Save classification cache to file"""
    cache_file = f"{SESSION_DIR}/classification_cache.pickle"
    try:
        with open(cache_file, 'wb') as f:
            pickle.dump(cache, f)
    except Exception as e:
        print(f"Error saving classification cache: {e}")

def should_use_ai(email_data, sender_domain):
    """
    Decide if AI classification is needed based on keyword confidence
    Returns True if AI is needed, False if fallback is sufficient
    """
    subject = email_data.get('subject', '').lower()
    snippet = email_data.get('snippet', '').lower()
    sender = email_data.get('sender', '').lower()
    
    # High-confidence spam indicators (2+ matches = no AI needed)
    spam_keywords = ['unsubscribe', 'click here', 'limited time', 'act now', 'free', 'win', 'lottery', 
                     'congratulations', 'viagra', 'casino', 'pills', 'weight loss', 'make money', 
                     'urgent', 'expire', 'million dollars', 'nigerian prince']
    spam_matches = sum(1 for keyword in spam_keywords if keyword in subject or keyword in snippet)
    
    # High-confidence newsletter indicators
    newsletter_keywords = ['newsletter', 'update', 'digest', 'weekly', 'monthly', 'subscription', 
                          'unsubscribe', 'preferences', 'mailing list']
    newsletter_matches = sum(1 for keyword in newsletter_keywords if keyword in subject or keyword in snippet)
    
    # High-confidence promotional indicators
    promo_keywords = ['sale', 'discount', 'offer', 'deal', 'promotion', 'coupon', 'shopping', 
                     '% off', 'save', 'limited time', 'special offer']
    promo_matches = sum(1 for keyword in promo_keywords if keyword in subject or keyword in snippet)
    
    # Domain-based confidence
    known_important_domains = ['gmail.com', 'outlook.com', 'hotmail.com', 'yahoo.com', 'company.com']
    domain_confidence = sender_domain in known_important_domains
    
    # If we have 2+ matches in any category, we're confident enough to skip AI
    if spam_matches >= 2 or newsletter_matches >= 2 or promo_matches >= 2:
        return False
    
    # If from known important domain and no spam indicators, likely important
    if domain_confidence and spam_matches == 0:
        return False
    
    # Otherwise, use AI for ambiguous cases
    return True

def get_emails_sequential(service, message_ids):
    """
    Fetch emails one by one sequentially with proper delays
    More reliable than parallel processing for Gmail API
    """
    emails = []
    total_emails = len(message_ids)
    
    print(f"Fetching {total_emails} emails sequentially...")
    
    for i, msg_id in enumerate(message_ids):
        try:
            # Get email content
            email_data = get_email_content(service, msg_id)
            emails.append(email_data)
            
            # Progress update every 10 emails
            if (i + 1) % 10 == 0 or i == 0:
                print(f"Fetched {i + 1}/{total_emails} emails...")
            
            # Small delay to be respectful to Gmail API (100ms between requests)
            time.sleep(0.1)
            
        except Exception as e:
            print(f"Error fetching email {msg_id}: {e}")
            # Add error email to maintain count
            emails.append({
                'id': msg_id,
                'subject': 'Error retrieving email',
                'sender': '',
                'date': '',
                'body': f'Error: {str(e)}',
                'snippet': 'Error retrieving email'
            })
            # Small delay even on error
            time.sleep(0.1)
    
    print(f"Completed fetching {len(emails)} emails sequentially")
    return emails

def classify_emails_batch_ai(emails_for_ai):
    """
    Classify multiple emails using Mistral AI in a single request
    Returns dict mapping email_id to classification result
    """
    if not emails_for_ai or not MISTRAL_API_KEY:
        return {}
    
    try:
        # Prepare batch prompt
        email_list = []
        for i, email in enumerate(emails_for_ai, 1):
            email_text = f"{i}. ID: {email['id']}, Subject: {email['subject']}, From: {email['sender']}, Snippet: {email['snippet'][:200]}"
            email_list.append(email_text)
        
        emails_text = "\n".join(email_list)
        
        prompt = f"""Classify the following emails into one of these categories:
IMPORTANT, NEWSLETTER, PROMOTIONAL, SPAM.

Return JSON only:
[
  {{"id": "<email_id>", "category": "<CATEGORY>"}},
  ...
]

Emails:
{emails_text}"""

        messages = [ChatMessage(role="user", content=prompt)]
        
        response = mistral_client.chat(
            model=MISTRAL_MODEL,
            messages=messages,
        )
        
        classification_text = response.choices[0].message.content.strip()
        
        # Parse JSON response
        try:
            # Remove any markdown formatting
            if "```json" in classification_text:
                classification_text = classification_text.split("```json")[1].split("```")[0]
            elif "```" in classification_text:
                classification_text = classification_text.split("```")[1].split("```")[0]
            
            classifications = json.loads(classification_text)
            
            # Convert to dict mapping email_id to classification
            result = {}
            for item in classifications:
                if 'id' in item and 'category' in item:
                    category = item['category'].upper()
                    if category in ['IMPORTANT', 'NEWSLETTER', 'PROMOTIONAL', 'SPAM']:
                        result[item['id']] = {
                            'category': category,
                            'explanation': f'AI batch classification: {category}'
                        }
            
            return result
            
        except json.JSONDecodeError as e:
            print(f"Error parsing AI response JSON: {e}")
            print(f"Response was: {classification_text}")
            return {}
            
    except Exception as e:
        print(f"Error in batch AI classification: {e}")
        return {}

def get_authenticated_service():
    """Get authenticated Gmail API service with proper scope validation"""
    creds = None

    # Check session for auth token
    if 'credentials' in session:
        try:
            creds_data = session['credentials']
            creds = pickle.loads(base64.b64decode(creds_data))
            
            # Validate scopes match current requirements
            if creds and hasattr(creds, 'scopes'):
                if not all(scope in creds.scopes for scope in SCOPES):
                    print("Scope mismatch detected, clearing credentials")
                    session.pop('credentials', None)
                    creds = None
        except Exception as e:
            print(f"Error loading session credentials: {str(e)}")
            session.pop('credentials', None)
            creds = None
    
    # Load existing token if available and not in session
    if not creds and os.path.exists(TOKEN_FILE):
        try:
            with open(TOKEN_FILE, 'rb') as token:
                creds = pickle.load(token)
                
            # Validate scopes for file-based credentials too
            if creds and hasattr(creds, 'scopes'):
                if not all(scope in creds.scopes for scope in SCOPES):
                    print("File token has wrong scopes, removing")
                    os.remove(TOKEN_FILE)
                    creds = None
        except Exception as e:
            print(f"Error loading token: {str(e)}")
            # If token is corrupted, we'll create a new one
            if os.path.exists(TOKEN_FILE):
                os.remove(TOKEN_FILE)
            creds = None

    # If no valid credentials, refresh or get new ones
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                # Save the refreshed credentials to session
                creds_bytes = pickle.dumps(creds)
                session['credentials'] = base64.b64encode(creds_bytes).decode()
            except Exception as e:
                print(f"Error refreshing token: {str(e)}")
                creds = None
                session.pop('credentials', None)
                # Remove bad token file
                if os.path.exists(TOKEN_FILE):
                    os.remove(TOKEN_FILE)
        else:
            # Clear any invalid session credentials
            session.pop('credentials', None)
            return None

        # Save the credentials for next run
        if creds:
            try:
                with open(TOKEN_FILE, 'wb') as token:
                    pickle.dump(creds, token)
            except Exception as e:
                print(f"Error saving token: {str(e)}")

    try:
        return build('gmail', 'v1', credentials=creds)
    except Exception as e:
        print(f"Error building service: {str(e)}")
        session.pop('credentials', None)
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        return None

def get_email_content(service, msg_id):
    """Get the subject and body of an email"""
    try:
        message = service.users().messages().get(userId='me', id=msg_id, format='full').execute()
        
        headers = message['payload']['headers']
        subject = ""
        sender = ""
        date = ""
        
        for header in headers:
            if header['name'] == 'Subject':
                subject = header['value']
            elif header['name'] == 'From':
                sender = header['value']
            elif header['name'] == 'Date':
                date = header['value']
        
        # Get email body
        body = ""
        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part['mimeType'] == 'text/plain':
                    body_data = part['body'].get('data', '')
                    if body_data:
                        body += base64.urlsafe_b64decode(body_data).decode('utf-8')
        else:
            body_data = message['payload']['body'].get('data', '')
            if body_data:
                body = base64.urlsafe_b64decode(body_data).decode('utf-8')
        
        # Truncate body if it's too long for the AI
        if len(body) > 8000:
            body = body[:8000] + "... (truncated)"
            
        return {
            'id': msg_id,
            'subject': subject,
            'sender': sender,
            'date': date,
            'body': body,
            'snippet': message.get('snippet', '')
        }
    except Exception as e:
        print(f"Error getting email content: {str(e)}")
        return {
            'id': msg_id,
            'subject': 'Error retrieving email',
            'sender': '',
            'date': '',
            'body': f'Error: {str(e)}',
            'snippet': 'Error retrieving email'
        }

def get_domain_from_email(email_str):
    """Extract domain from email address"""
    try:
        # Basic parsing of email format
        if '<' in email_str and '>' in email_str:
            # Format: "Name <email@domain.com>"
            email = email_str.split('<')[1].split('>')[0]
        else:
            # Format: email@domain.com
            email = email_str
        
        # Extract domain
        domain = email.split('@')[1].strip().lower() if '@' in email else ""
        return domain
    except Exception as e:
        print(f"Error extracting domain: {str(e)}")
        return ""

def fallback_classify_email(email_data, sender_domain):
    """
    Fallback classification when AI is unavailable
    Uses simple keyword-based rules
    """
    subject = email_data.get('subject', '').lower()
    snippet = email_data.get('snippet', '').lower()
    sender = email_data.get('sender', '').lower()
    
    # Check for spam indicators
    spam_keywords = ['unsubscribe', 'click here', 'limited time', 'act now', 'free', 'win', 'lottery', 
                     'congratulations', 'viagra', 'casino', 'pills', 'weight loss', 'make money']
    if any(keyword in subject or keyword in snippet for keyword in spam_keywords):
        return {
            'category': 'SPAM',
            'explanation': 'Keyword-based classification: Contains spam indicators'
        }
    
    # Check for newsletters
    newsletter_keywords = ['newsletter', 'update', 'digest', 'weekly', 'monthly', 'subscription']
    if any(keyword in subject or keyword in snippet for keyword in newsletter_keywords):
        return {
            'category': 'NEWSLETTER',
            'explanation': 'Keyword-based classification: Newsletter indicators found'
        }
    
    # Check for promotional emails
    promo_keywords = ['sale', 'discount', 'offer', 'deal', 'promotion', 'coupon', 'shopping']
    if any(keyword in subject or keyword in snippet for keyword in promo_keywords):
        return {
            'category': 'PROMOTIONAL',
            'explanation': 'Keyword-based classification: Promotional indicators found'
        }
    
    # Check if from known domains
    important_domains = ['gmail.com', 'outlook.com', 'hotmail.com', 'yahoo.com']
    if sender_domain in important_domains or not sender_domain:
        return {
            'category': 'IMPORTANT',
            'explanation': 'Keyword-based classification: From personal email domain'
        }
    
    # Default to promotional for unknown cases
    return {
        'category': 'PROMOTIONAL',
        'explanation': 'Keyword-based classification: Default classification'
    }

def classify_email(email_data, unopened_domains=None):
    """
    Use Mistral AI to classify emails with advanced filtering and fallback
    - Uses domain intelligence for unopened email domains over 30 days
    - Falls back to keyword-based classification if AI fails
    - Returns classification and explanation
    """
    try:
        # Extract sender domain for domain-based filtering
        sender_domain = get_domain_from_email(email_data['sender'])
        
        # Advanced filtering: Auto-categorize as SPAM if from domains unopened for 30+ days
        if unopened_domains and sender_domain and sender_domain in unopened_domains:
            return {
                'category': 'SPAM',
                'explanation': f'Auto-filtered: From domain {sender_domain} which has unopened emails for 30+ days'
            }
        
        # Check if Mistral API key is available
        if not MISTRAL_API_KEY:
            return fallback_classify_email(email_data, sender_domain)
            
        # Try to use Mistral AI to classify
        try:
            prompt = f"""
            Analyze the following email and determine if it should be considered spam, promotional, newsletter, or important.
            
            From: {email_data['sender']}
            Subject: {email_data['subject']}
            Date: {email_data['date']}
            
            Content:
            {email_data['snippet']}
            
            Additional email body:
            {email_data['body'][:1000] if len(email_data['body']) > 0 else "(No body)"}
            
            Classify this email into one of these categories:
            1. IMPORTANT - Personal communications, work-related, or otherwise critical emails
            2. NEWSLETTER - Regular updates you might want to read but aren't urgent
            3. PROMOTIONAL - Marketing or sales emails that aren't deceptive
            4. SPAM - Unwanted, possibly deceptive, or useless emails
            
            Return ONLY the category name (IMPORTANT, NEWSLETTER, PROMOTIONAL, or SPAM) and a very brief explanation (under 20 words).
            Format: CATEGORY: brief explanation
            """

            messages = [ChatMessage(role="user", content=prompt)]
            
            response = mistral_client.chat(
                model=MISTRAL_MODEL,
                messages=messages,
            )
            
            classification_text = response.choices[0].message.content.strip()
            
            # Extract category from response
            parts = classification_text.split(':', 1)
            category = parts[0].strip().upper() if len(parts) > 0 else "UNKNOWN"
            explanation = parts[1].strip() if len(parts) > 1 else ""
            
            # Standardize category names
            if "IMPORTANT" in category:
                final_category = "IMPORTANT"
            elif "NEWSLETTER" in category:
                final_category = "NEWSLETTER"
            elif "PROMOTIONAL" in category:
                final_category = "PROMOTIONAL"
            elif "SPAM" in category:
                final_category = "SPAM"
            else:
                final_category = "UNKNOWN"
                
            return {
                'category': final_category,
                'explanation': explanation
            }
            
        except Exception as ai_error:
            # If AI fails (rate limit, etc.), use fallback classification
            print(f"AI classification failed, using fallback: {str(ai_error)}")
            result = fallback_classify_email(email_data, sender_domain)
            result['explanation'] += f" (AI unavailable: rate limit)"
            return result
            
    except Exception as e:
        print(f"Error classifying email: {str(e)}")
        return {
            'category': 'ERROR',
            'explanation': f'Error analyzing email: {str(e)}'
        }

@app.route('/')
def index():
    """Landing page with Google auth"""
    # Check if user is already authenticated
    service = get_authenticated_service()
    if service:
        return redirect(url_for('home'))
    return render_template('index.html')
    
@app.route('/home')
def home():
    """Home page with overview of the app"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
        
    # Default values
    session.setdefault('email_count', 100)
    session.setdefault('days_old', 30)
    
    # Load recent scan data if available
    categorized_emails = load_session_data('categorized_emails') or {
        'IMPORTANT': [],
        'NEWSLETTER': [],
        'PROMOTIONAL': [],
        'SPAM': [],
        'ERROR': []
    }
    
    return render_template('home.html', 
                          email_count=session.get('email_count', 100),
                          days_old=session.get('days_old', 30),
                          categorized_emails=categorized_emails)

@app.route('/login')
def login():
    """Handle Google OAuth login"""
    # Create flow instance to manage the OAuth 2.0 Authorization Grant Flow
    flow = InstalledAppFlow.from_client_secrets_file(
        'credentials.json', scopes=SCOPES)
    
    # For Replit, use the proper public URL
    # We need to construct a URL that will be accessible from outside Replit
    host = request.headers.get('X-Forwarded-Host', request.host)
    if ':' in host:  # Remove port if present
        host = host.split(':', 1)[0]
        
    # Determine protocol
    proto = request.headers.get('X-Forwarded-Proto', 'https')
    
    # Construct redirect URI
    redirect_uri = f"{proto}://{host}/oauth2callback"
    print(f"Using redirect URI: {redirect_uri}")
    
    flow.redirect_uri = redirect_uri
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='false',
        prompt='consent')
    
    # Store the state for later validation in the callback
    session['state'] = state
    
    return redirect(authorization_url)

@app.route('/oauth2callback')
def oauth2callback():
    """Process OAuth2 callback from Google"""
    try:
        # Check for state from original authorization request
        state = session.get('state')
        
        if not state:
            flash('Authorization failed: Invalid state', 'error')
            return redirect(url_for('index'))
        
        # Create flow using the same configuration as login
        flow = InstalledAppFlow.from_client_secrets_file(
            'credentials.json', scopes=SCOPES)
        
        # Set up the redirect URI to match what was used in authorization
        host = request.headers.get('X-Forwarded-Host', request.host)
        if ':' in host:
            host = host.split(':', 1)[0]
        proto = request.headers.get('X-Forwarded-Proto', 'https')
        redirect_uri = f"{proto}://{host}/oauth2callback"
        flow.redirect_uri = redirect_uri
        
        # Fetch the token using the authorization response
        authorization_response = request.url.replace('http://', 'https://')
        flow.fetch_token(authorization_response=authorization_response)
        
        # Save credentials
        creds = flow.credentials
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
        
        # Get user info from Google to create/login Flask user
        try:
            from googleapiclient.discovery import build
            gmail_service = build('gmail', 'v1', credentials=creds)
            profile = gmail_service.users().getProfile(userId='me').execute()
            gmail_address = profile['emailAddress']
        except Exception as profile_error:
            print(f"Error getting Gmail profile: {profile_error}")
            # If we can't get profile, use a default approach
            gmail_address = f"user_{int(time.time())}@gmail.com"
        
        # Create or find user in database
        conn = get_db_connection()
        if conn:
            cur = conn.cursor()
            # Check if user exists
            cur.execute("SELECT id, username, email, is_admin FROM users WHERE email = %s", (gmail_address,))
            user_data = cur.fetchone()
            
            if not user_data:
                # Create new user with Gmail info
                username = gmail_address.split('@')[0]  # Use email prefix as username
                # Make sure username is unique
                cur.execute("SELECT COUNT(*) FROM users WHERE username = %s", (username,))
                if cur.fetchone()[0] > 0:
                    username = f"{username}_{int(time.time())}"  # Add timestamp if duplicate
                
                cur.execute(
                    "INSERT INTO users (username, email, password_hash, is_admin) VALUES (%s, %s, %s, %s) RETURNING id",
                    (username, gmail_address, generate_password_hash('oauth_user'), False)
                )
                user_id = cur.fetchone()[0]
                conn.commit()
                
                # Create User object for Flask-Login
                user = User(user_id, username, gmail_address, False)
            else:
                # Use existing user
                user = User(user_data[0], user_data[1], user_data[2], user_data[3])
                # Update last login
                cur.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user.id,))
                conn.commit()
            
            cur.close()
            conn.close()
            
            # Log the user into Flask-Login
            login_user(user)
            
        flash('Successfully connected to Gmail!', 'success')
        return redirect(url_for('dashboard'))
        
    except Exception as e:
        print(f"OAuth2 callback error: {str(e)}")
        flash(f'Authorization failed: {str(e)}', 'error')
        return redirect(url_for('index'))

# Traditional Authentication Routes
@app.route('/auth/login', methods=['GET', 'POST'])
def auth_login():
    """Traditional username/password login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user_data = User.get_by_username(username)
        if user_data and check_password_hash(user_data['password_hash'], password):
            user = User(user_data['id'], user_data['username'], user_data['email'], user_data['is_admin'])
            login_user(user)
            
            # Update last login
            conn = get_db_connection()
            if conn:
                cur = conn.cursor()
                cur.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user.id,))
                conn.commit()
                cur.close()
                conn.close()
            
            # Log usage
            log_user_action(user.id, 'login')
            
            flash('Login successful!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('auth/login.html')

@app.route('/auth/register', methods=['GET', 'POST'])
def auth_register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Validate input
        if not username or not email or not password:
            flash('All fields are required', 'error')
            return render_template('auth/register.html')
        
        # Check if user exists
        if User.get_by_username(username):
            flash('Username already exists', 'error')
            return render_template('auth/register.html')
        
        # Create new user
        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        if conn:
            try:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s) RETURNING id",
                    (username, email, password_hash)
                )
                user_id = cur.fetchone()[0]
                conn.commit()
                cur.close()
                conn.close()
                
                # Log registration
                log_user_action(user_id, 'register')
                
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('auth_login'))
            except Exception as e:
                flash('Registration failed. Username or email may already exist.', 'error')
                conn.rollback()
                cur.close()
                conn.close()
    
    return render_template('auth/register.html')

@app.route('/auth/logout')
@login_required
def auth_logout():
    """User logout"""
    log_user_action(current_user.id, 'logout')
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('auth_login'))

def log_user_action(user_id, action, details=None):
    """Log user actions for analytics"""
    conn = get_db_connection()
    if conn:
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO usage_logs (user_id, action, details) VALUES (%s, %s, %s)",
                (user_id, action, json.dumps(details) if details else None)
            )
            conn.commit()
            cur.close()
        except Exception as e:
            print(f"Error logging action: {e}")
        finally:
            conn.close()

# Admin Panel Routes
@app.route('/admin')
@login_required
def admin_panel():
    """Admin dashboard"""
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    if not conn:
        flash('Database connection error', 'error')
        return redirect(url_for('dashboard'))
    
    try:
        cur = conn.cursor()
        
        # Get user statistics
        cur.execute("SELECT COUNT(*) FROM users")
        total_users = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM users WHERE last_login > CURRENT_DATE - INTERVAL '7 days'")
        active_users = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM feedback WHERE status = 'open'")
        open_feedback = cur.fetchone()[0]
        
        cur.execute("SELECT SUM(total_scans) FROM users")
        total_scans = cur.fetchone()[0] or 0
        
        # Get recent users
        cur.execute("""
            SELECT id, username, email, created_at, last_login, total_scans 
            FROM users 
            ORDER BY created_at DESC LIMIT 10
        """)
        recent_users = cur.fetchall()
        
        # Get recent feedback
        cur.execute("""
            SELECT f.id, f.title, f.message, f.category, f.status, f.created_at, u.username
            FROM feedback f
            JOIN users u ON f.user_id = u.id
            ORDER BY f.created_at DESC LIMIT 10
        """)
        recent_feedback = cur.fetchall()
        
        cur.close()
        conn.close()
        
        return render_template('admin/dashboard.html',
                             total_users=total_users,
                             active_users=active_users,
                             open_feedback=open_feedback,
                             total_scans=total_scans,
                             recent_users=recent_users,
                             recent_feedback=recent_feedback)
    except Exception as e:
        flash(f'Error loading admin data: {e}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/admin/users')
@login_required
def admin_users():
    """Admin user management"""
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, username, email, created_at, last_login, total_scans, total_emails_processed, is_admin
            FROM users 
            ORDER BY created_at DESC
        """)
        users = cur.fetchall()
        cur.close()
        conn.close()
        return render_template('admin/users.html', users=users)
    
    flash('Database connection error', 'error')
    return redirect(url_for('admin_panel'))

@app.route('/admin/feedback')
@login_required
def admin_feedback():
    """Admin feedback management"""
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT f.id, f.title, f.message, f.category, f.status, f.created_at, u.username
            FROM feedback f
            JOIN users u ON f.user_id = u.id
            ORDER BY f.created_at DESC
        """)
        feedback_list = cur.fetchall()
        cur.close()
        conn.close()
        return render_template('admin/feedback.html', feedback_list=feedback_list)
    
    flash('Database connection error', 'error')
    return redirect(url_for('admin_panel'))

# Feedback System Routes
@app.route('/feedback', methods=['GET', 'POST'])
@login_required
def submit_feedback():
    """Submit feedback"""
    if request.method == 'POST':
        title = request.form.get('title')
        message = request.form.get('message')
        category = request.form.get('category', 'general')
        
        if not title or not message:
            flash('Title and message are required', 'error')
            return render_template('feedback/submit.html')
        
        conn = get_db_connection()
        if conn:
            try:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO feedback (user_id, title, message, category) VALUES (%s, %s, %s, %s)",
                    (current_user.id, title, message, category)
                )
                conn.commit()
                cur.close()
                conn.close()
                
                # Log feedback submission
                log_user_action(current_user.id, 'feedback_submit', {'title': title, 'category': category})
                
                flash('Feedback submitted successfully!', 'success')
                return redirect(url_for('feedback_list'))
            except Exception as e:
                flash('Error submitting feedback', 'error')
                conn.rollback()
                cur.close()
                conn.close()
    
    return render_template('feedback/submit.html')

@app.route('/feedback/list')
def feedback_list():
    """Global feedback page - all users can see all feedback"""
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT f.id, f.title, f.message, f.category, f.status, f.created_at, u.username
            FROM feedback f
            JOIN users u ON f.user_id = u.id
            ORDER BY f.created_at DESC
        """)
        feedback_items = cur.fetchall()
        cur.close()
        conn.close()
        return render_template('feedback/list.html', feedback_items=feedback_items)
    
    flash('Database connection error', 'error')
    return redirect(url_for('dashboard'))

@app.route('/api/feedback', methods=['POST'])
@login_required
def api_submit_feedback():
    """API endpoint for feedback submission (for feedback bubble)"""
    data = request.get_json()
    
    if not data or not data.get('title') or not data.get('message'):
        return jsonify({'error': 'Title and message are required'}), 400
    
    title = data.get('title')
    message = data.get('message')
    category = data.get('category', 'general')
    
    conn = get_db_connection()
    if conn:
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO feedback (user_id, title, message, category) VALUES (%s, %s, %s, %s) RETURNING id",
                (current_user.id, title, message, category)
            )
            feedback_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()
            
            # Log feedback submission
            log_user_action(current_user.id, 'feedback_submit', {'title': title, 'category': category})
            
            return jsonify({'success': True, 'feedback_id': feedback_id})
        except Exception as e:
            conn.rollback()
            cur.close()
            conn.close()
            return jsonify({'error': 'Database error'}), 500
    
    return jsonify({'error': 'Database connection error'}), 500

@app.route('/admin/feedback/<int:feedback_id>/status', methods=['POST'])
@login_required
def update_feedback_status(feedback_id):
    """Update feedback status (admin only)"""
    if not current_user.is_admin:
        return jsonify({'error': 'Access denied'}), 403
    
    data = request.get_json()
    new_status = data.get('status')
    
    if new_status not in ['open', 'in_progress', 'resolved', 'closed']:
        return jsonify({'error': 'Invalid status'}), 400
    
    conn = get_db_connection()
    if conn:
        try:
            cur = conn.cursor()
            if new_status == 'resolved':
                cur.execute(
                    "UPDATE feedback SET status = %s, resolved_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (new_status, feedback_id)
                )
            else:
                cur.execute(
                    "UPDATE feedback SET status = %s WHERE id = %s",
                    (new_status, feedback_id)
                )
            conn.commit()
            cur.close()
            conn.close()
            
            return jsonify({'success': True})
        except Exception as e:
            conn.rollback()
            cur.close()
            conn.close()
            return jsonify({'error': 'Database error'}), 500
    
    return jsonify({'error': 'Database connection error'}), 500
    
    try:
        # Create flow with state from session
        flow = InstalledAppFlow.from_client_secrets_file(
            'credentials.json', scopes=SCOPES)
            
        # Use same redirect URI construction as in the login route
        host = request.headers.get('X-Forwarded-Host', request.host)
        if ':' in host:  # Remove port if present
            host = host.split(':', 1)[0]
            
        # Determine protocol
        proto = request.headers.get('X-Forwarded-Proto', 'https')
        
        # Construct redirect URI
        redirect_uri = f"{proto}://{host}/oauth2callback"
        print(f"Using callback redirect URI: {redirect_uri}")
        
        flow.redirect_uri = redirect_uri
        
        # Use the authorization server's response to fetch the OAuth 2.0 tokens
        authorization_response = request.url
        flow.fetch_token(authorization_response=authorization_response)
        
        # Store credentials in session
        credentials = flow.credentials
        
        # Validate that we got the right scopes
        if hasattr(credentials, 'scopes'):
            print(f"Received scopes: {credentials.scopes}")
            if not all(scope in credentials.scopes for scope in SCOPES):
                print("Warning: Did not receive all requested scopes")
        
        creds_bytes = pickle.dumps(credentials)
        session['credentials'] = base64.b64encode(creds_bytes).decode()
        
        # Save to file as well for persistence
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(credentials, token)
            
        flash('Successfully authenticated with Google', 'success')
        return redirect(url_for('dashboard'))
        
    except Exception as e:
        flash(f'Authentication error: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/logout')
def logout():
    """Log out by clearing session and token"""
    # Clear session
    session.clear()
    
    # Remove token file if exists
    if os.path.exists(TOKEN_FILE):
        os.remove(TOKEN_FILE)
        
    # Clear any session data files
    clear_session_data()
    
    flash('Successfully logged out', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard after authentication"""
    service = get_authenticated_service()
    if not service:
        flash('Gmail authentication required', 'error')
        return redirect(url_for('index'))
    
    # Default values
    session.setdefault('email_count', 100)
    session.setdefault('days_old', 30)
    
    return render_template('dashboard.html', 
                          email_count=session.get('email_count', 100),
                          days_old=session.get('days_old', 30))

def get_unopened_domains(service, days=30):
    """
    Identify email domains that haven't been opened for at least 30 days
    This helps with detecting low-engagement senders for auto-filtering
    """
    unopened_domains = set()
    opened_domains = set()
    
    try:
        # First, find recent read emails (to exclude their domains)
        # Query for emails that have been read in last 30 days
        read_query = "is:read newer_than:30d"
        read_results = service.users().messages().list(userId='me', q=read_query, maxResults=500).execute()
        read_messages = read_results.get('messages', [])
        
        # Extract domains from recently read emails
        for message in read_messages[:500]:
            try:
                email_data = get_email_content(service, message['id'])
                domain = get_domain_from_email(email_data['sender'])
                if domain:
                    opened_domains.add(domain)
            except Exception as e:
                print(f"Error processing read message {message.get('id', 'unknown')}: {str(e)}")
        
        print(f"Found {len(opened_domains)} recently opened domains")
        
        # Now find unread older emails
        unread_query = "is:unread older_than:30d"
        unread_results = service.users().messages().list(userId='me', q=unread_query, maxResults=500).execute()
        unread_messages = unread_results.get('messages', [])
        
        # Process domains from unread emails
        domain_counts = {}
        for message in unread_messages[:500]:
            try:
                email_data = get_email_content(service, message['id'])
                domain = get_domain_from_email(email_data['sender'])
                
                if domain and domain not in opened_domains:
                    domain_counts[domain] = domain_counts.get(domain, 0) + 1
                    # Add domains with at least 3 unopened emails
                    if domain_counts[domain] >= 3:
                        unopened_domains.add(domain)
            except Exception as e:
                print(f"Error processing unread message {message.get('id', 'unknown')}: {str(e)}")
        
        print(f"Found {len(unopened_domains)} unopened domains with 3+ unread emails")
        return list(unopened_domains)
    except Exception as e:
        print(f"Error analyzing email engagement patterns: {str(e)}")
        return []

@app.route('/scan', methods=['POST'])
def scan_emails():
    """Optimized email scanning with parallel fetching, hybrid classification, and caching"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    try:
        start_time = time.time()
        
        # Get parameters from form
        email_count = int(request.form.get('email_count', 100))
        days_old = int(request.form.get('days_old', 30))
        
        # Save to session for persistence
        session['email_count'] = email_count
        session['days_old'] = days_old
        
        # Build query
        query = f"older_than:{days_old}d"
        
        # Get message IDs from Gmail
        print(f"Fetching email list...")
        results = service.users().messages().list(userId='me', q=query, maxResults=email_count).execute()
        messages = results.get('messages', [])
        
        if not messages:
            flash(f'No emails found older than {days_old} days', 'info')
            return redirect(url_for('dashboard'))
            
        # Get unopened domains for advanced filtering
        print(f"Analyzing domain patterns...")
        unopened_domains = get_unopened_domains(service)
        
        # Load classification cache
        classification_cache = load_classification_cache()
        
        # Sequential email fetching for reliability
        message_ids = [msg['id'] for msg in messages[:email_count]]
        emails = get_emails_sequential(service, message_ids)
        
        # Initialize result categories
        categorized_emails = {
            'IMPORTANT': [],
            'NEWSLETTER': [],
            'PROMOTIONAL': [],
            'SPAM': [],
            'ERROR': []
        }
        
        # Separate emails into cached, fallback, and AI categories
        cached_emails = []
        fallback_emails = []
        ai_emails = []
        
        print(f"Analyzing emails for classification strategy...")
        for email_data in emails:
            email_id = email_data['id']
            
            # Check cache first
            if email_id in classification_cache:
                cached_emails.append((email_data, classification_cache[email_id]))
                continue
            
            # Extract sender domain
            sender_domain = get_domain_from_email(email_data['sender'])
            
            # Check if from unopened domain (auto-spam)
            if unopened_domains and sender_domain and sender_domain in unopened_domains:
                classification = {
                    'category': 'SPAM',
                    'explanation': f'Auto-filtered: From domain {sender_domain} with 30+ days unopened emails'
                }
                fallback_emails.append((email_data, classification))
                classification_cache[email_id] = classification
                continue
            
            # Decide whether to use AI or fallback
            if should_use_ai(email_data, sender_domain):
                ai_emails.append(email_data)
            else:
                # Use fallback classification
                classification = fallback_classify_email(email_data, sender_domain)
                fallback_emails.append((email_data, classification))
                classification_cache[email_id] = classification
        
        print(f"Classification strategy: {len(cached_emails)} cached, {len(fallback_emails)} fallback, {len(ai_emails)} AI")
        
        # Process cached emails
        for email_data, classification in cached_emails:
            email_data['classification'] = classification
            categorized_emails[classification['category']].append(email_data)
        
        # Process fallback emails
        for email_data, classification in fallback_emails:
            email_data['classification'] = classification
            categorized_emails[classification['category']].append(email_data)
        
        # Process AI emails in batches
        if ai_emails:
            print(f"Processing {len(ai_emails)} emails with AI in batches...")
            batch_size = 10
            ai_processed = 0
            
            for i in range(0, len(ai_emails), batch_size):
                batch = ai_emails[i:i + batch_size]
                print(f"AI batch {i//batch_size + 1}: Processing {len(batch)} emails...")
                
                try:
                    # Get AI classifications for this batch
                    ai_classifications = classify_emails_batch_ai(batch)
                    
                    # Process results
                    for email_data in batch:
                        email_id = email_data['id']
                        
                        if email_id in ai_classifications:
                            classification = ai_classifications[email_id]
                        else:
                            # Fallback if AI failed for this email
                            sender_domain = get_domain_from_email(email_data['sender'])
                            classification = fallback_classify_email(email_data, sender_domain)
                            classification['explanation'] += ' (AI fallback)'
                        
                        # Cache the result
                        classification_cache[email_id] = classification
                        
                        # Store the email
                        email_data['classification'] = classification
                        categorized_emails[classification['category']].append(email_data)
                        
                        ai_processed += 1
                    
                    print(f"AI batch complete: {ai_processed}/{len(ai_emails)} processed")
                    
                    # Small delay between batches to be nice to the API
                    if i + batch_size < len(ai_emails):
                        time.sleep(0.5)
                        
                except Exception as e:
                    print(f"Error in AI batch processing: {e}")
                    # Fallback classification for this entire batch
                    for email_data in batch:
                        sender_domain = get_domain_from_email(email_data['sender'])
                        classification = fallback_classify_email(email_data, sender_domain)
                        classification['explanation'] += ' (AI error fallback)'
                        
                        classification_cache[email_data['id']] = classification
                        email_data['classification'] = classification
                        categorized_emails[classification['category']].append(email_data)
                        ai_processed += 1
        
        # Save updated classification cache
        save_classification_cache(classification_cache)
        
        # Store results in file-based session
        save_session_data('categorized_emails', categorized_emails)
        
        # Update session flags and stats
        session['has_email_results'] = True
        total_processed = len(emails)
        session['total_emails_scanned'] = session.get('total_emails_scanned', 0) + total_processed
        session['last_scan_date'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # Update category counts for stats
        session['important_count'] = len(categorized_emails['IMPORTANT'])
        session['newsletter_count'] = len(categorized_emails['NEWSLETTER'])
        session['promotional_count'] = len(categorized_emails['PROMOTIONAL'])
        session['spam_count'] = len(categorized_emails['SPAM'])
        
        # Performance metrics
        end_time = time.time()
        scan_duration = end_time - start_time
        emails_per_second = total_processed / scan_duration if scan_duration > 0 else 0
        
        # Log completion with performance stats
        print(f"SCAN COMPLETED!")
        print(f"Processed {total_processed} emails in {scan_duration:.1f} seconds ({emails_per_second:.1f} emails/sec)")
        print(f"Categories: IMPORTANT:{len(categorized_emails['IMPORTANT'])}, NEWSLETTER:{len(categorized_emails['NEWSLETTER'])}, PROMOTIONAL:{len(categorized_emails['PROMOTIONAL'])}, SPAM:{len(categorized_emails['SPAM'])}")
        print(f"Cache hits: {len(cached_emails)}, Fallback: {len(fallback_emails)}, AI: {len(ai_emails)}")
        
        flash(f'Successfully scanned {total_processed} emails in {scan_duration:.1f}s!', 'success')
        return redirect(url_for('results'))
        
    except Exception as e:
        print(f"Error in scan_emails: {str(e)}")
        flash(f'Error scanning emails: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/results')
def results():
    """Show scan results"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    # Check if we have results in the file-based session
    if session.get('has_email_results'):
        categorized_emails = load_session_data('categorized_emails')
        if categorized_emails:
            return render_template('results.html', categorized_emails=categorized_emails)
    
    # Check if we have results in the regular session (fallback)
    categorized_emails = session.get('categorized_emails')
    if categorized_emails:
        return render_template('results.html', categorized_emails=categorized_emails)
        
    # No results found
    flash('No scan results found. Please run a scan first.', 'warning')
    return redirect(url_for('dashboard'))

@app.route('/stats')
def stats():
    """Display stats about email cleaning"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
        
    # Get stats from session if available
    stats_data = {
        'emails_scanned': session.get('total_emails_scanned', 0),
        'emails_cleaned': session.get('total_emails_cleaned', 0),
        'last_scan_date': session.get('last_scan_date', 'Never'),
        'categories': {
            'IMPORTANT': session.get('important_count', 0),
            'NEWSLETTER': session.get('newsletter_count', 0),
            'PROMOTIONAL': session.get('promotional_count', 0),
            'SPAM': session.get('spam_count', 0)
        }
    }
    
    return render_template('stats.html', stats=stats_data)

@app.route('/trash')
def trash():
    """Access Gmail trash and take additional actions"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    # Get count of emails in trash
    try:
        # Get messages in TRASH with a higher limit to get a better estimate
        results = service.users().messages().list(
            userId='me', 
            labelIds=['TRASH'],
            maxResults=500  # Request up to 500 messages to get a more accurate count
        ).execute()
        
        # Get count from messages list
        messages = results.get('messages', [])
        trash_count = len(messages)
        
        # If we have nextPageToken, there are more messages
        if 'nextPageToken' in results:
            # There are more than 500 messages, use resultSizeEstimate
            if 'resultSizeEstimate' in results:
                trash_count = results['resultSizeEstimate']
            else:
                trash_count = str(trash_count) + "+"  # Indicate there are more
    except Exception as e:
        print(f"Error accessing trash: {str(e)}")
        flash(f'Error accessing trash: {str(e)}', 'error')
        trash_count = 'Unknown'
    
    return render_template('trash.html', trash_count=trash_count)

@app.route('/empty_trash', methods=['POST'])
def empty_trash():
    """Empty Gmail trash using batch deletion for efficiency"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    try:
        # Get all email IDs in trash
        all_messages = []
        page_token = None
        
        # Get all messages in trash (may require multiple pages)
        while True:
            results = service.users().messages().list(
                userId='me', 
                labelIds=['TRASH'],
                maxResults=500,
                pageToken=page_token
            ).execute()
            
            messages = results.get('messages', [])
            all_messages.extend(messages)
            
            page_token = results.get('nextPageToken')
            if not page_token:
                break
        
        if not all_messages:
            flash('No emails found in trash to delete', 'info')
            return redirect(url_for('trash'))
        
        # Batch delete in chunks of 1000 (Gmail API limit)
        deleted_count = 0
        chunk_size = 1000
        
        for i in range(0, len(all_messages), chunk_size):
            chunk = all_messages[i:i + chunk_size]
            message_ids = [msg['id'] for msg in chunk]
            
            try:
                # Use batch delete for better performance
                service.users().messages().batchDelete(
                    userId='me', 
                    body={'ids': message_ids}
                ).execute()
                deleted_count += len(message_ids)
                print(f"Batch deleted {len(message_ids)} messages")
            except Exception as e:
                print(f"Error in batch delete: {str(e)}")
                # Fallback to individual deletion for this chunk
                for msg_id in message_ids:
                    try:
                        service.users().messages().delete(userId='me', id=msg_id).execute()
                        deleted_count += 1
                    except Exception as individual_error:
                        print(f"Error deleting individual message {msg_id}: {str(individual_error)}")
        
        if deleted_count > 0:
            flash(f'Successfully deleted {deleted_count} emails from trash', 'success')
        else:
            flash('Failed to delete emails from trash. Check permissions.', 'error')
            
    except Exception as e:
        print(f"Error emptying trash: {str(e)}")
        flash(f'Error emptying trash: {str(e)}', 'error')
    
    return redirect(url_for('trash'))

@app.route('/settings')
def settings():
    """App settings page"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    # Get current settings
    email_count = session.get('email_count', 100)
    days_old = session.get('days_old', 30)
    
    return render_template('settings.html', 
                          email_count=email_count, 
                          days_old=days_old)

@app.route('/save_settings', methods=['POST'])
def save_settings():
    """Save app settings"""
    try:
        email_count = int(request.form.get('email_count', 100))
        days_old = int(request.form.get('days_old', 30))
        
        session['email_count'] = email_count
        session['days_old'] = days_old
        
        flash('Settings saved successfully', 'success')
    except Exception as e:
        flash(f'Error saving settings: {str(e)}', 'error')
    
    return redirect(url_for('settings'))

@app.route('/action', methods=['POST'])
def take_action():
    """Take action on categorized emails"""
    service = get_authenticated_service()
    if not service:
        flash('Authentication required', 'error')
        return redirect(url_for('index'))
    
    try:
        action = request.form.get('action')
        category = request.form.get('category')
        email_id = request.form.get('email_id')
        
        # Check if action is missing
        if not action:
            flash('No action specified', 'error')
            return redirect(url_for('results'))
            
        # Single email processing
        if email_id:
            # Handle individual email action
            if action == 'trash':
                try:
                    service.users().messages().trash(userId='me', id=email_id).execute()
                    session['total_emails_cleaned'] = session.get('total_emails_cleaned', 0) + 1
                    flash('Email moved to trash successfully', 'success')
                except Exception as e:
                    flash(f'Error trashing email: {str(e)}', 'error')
                return redirect(url_for('results'))
            return redirect(url_for('results'))
            
        # Bulk email processing - Require category
        if not category:
            flash('No category specified', 'error')
            return redirect(url_for('results'))
        
        # Try to get emails from file session first, then fallback to regular session
        categorized_emails = None
        if session.get('has_email_results'):
            categorized_emails = load_session_data('categorized_emails')
        
        if not categorized_emails:
            categorized_emails = session.get('categorized_emails', {})
            
        if not categorized_emails:
            flash('No emails found to process', 'error')
            return redirect(url_for('results'))
            
        emails_to_process = categorized_emails.get(category, [])
        
        if not emails_to_process:
            flash(f'No {category.lower()} emails found to process', 'warning')
            return redirect(url_for('results'))
        
        # Initialize counters
        success_count = 0
        error_count = 0
        
        if action == 'trash':
            # Move emails to trash
            for email in emails_to_process:
                try:
                    service.users().messages().trash(userId='me', id=email['id']).execute()
                    success_count += 1
                except Exception as e:
                    print(f"Error trashing email {email['id']}: {str(e)}")
                    error_count += 1
            
            # Update stats about cleaned emails
            session['total_emails_cleaned'] = session.get('total_emails_cleaned', 0) + success_count
            flash(f'Successfully moved {success_count} emails to trash. {error_count} errors.', 'success' if error_count == 0 else 'warning')
            
        elif action == 'label':
            # Create or get label
            label_name = f"AI-{category}"
            
            # Check if label exists
            labels_response = service.users().labels().list(userId='me').execute()
            labels = labels_response.get('labels', [])
            
            label_id = None
            for label in labels:
                if label['name'] == label_name:
                    label_id = label['id']
                    break
            
            # Create label if not found
            if not label_id:
                label_data = {'name': label_name, 'labelListVisibility': 'labelShow', 'messageListVisibility': 'show'}
                created_label = service.users().labels().create(userId='me', body=label_data).execute()
                label_id = created_label['id']
            
            # Apply label to all emails
            for email in emails_to_process:
                try:
                    service.users().messages().modify(
                        userId='me', 
                        id=email['id'],
                        body={'addLabelIds': [label_id]}
                    ).execute()
                    success_count += 1
                except Exception as e:
                    print(f"Error labeling email {email['id']}: {str(e)}")
                    error_count += 1
            
            flash(f'Successfully labeled {success_count} emails as {label_name}. {error_count} errors.', 'success' if error_count == 0 else 'warning')
        
        # Remove processed category from cached data
        if success_count > 0:
            categorized_emails[category] = []
            
            # Update both storage mechanisms
            if session.get('has_email_results'):
                save_session_data('categorized_emails', categorized_emails)
            else:
                session['categorized_emails'] = categorized_emails
        
        return redirect(url_for('results'))
    except Exception as e:
        flash(f'Error processing emails: {str(e)}', 'error')
        return redirect(url_for('results'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT)