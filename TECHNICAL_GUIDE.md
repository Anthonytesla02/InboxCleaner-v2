# AI-Powered Email Inbox Cleaner - Complete Technical Guide

## Table of Contents
1. [Application Overview](#application-overview)
2. [Architecture & Design](#architecture--design)
3. [Authentication System](#authentication-system)
4. [Email Processing Engine](#email-processing-engine)
5. [AI Classification System](#ai-classification-system)
6. [Session Management](#session-management)
7. [Email Operations](#email-operations)
8. [Web Interface](#web-interface)
9. [Error Handling & Rate Limiting](#error-handling--rate-limiting)
10. [Security Considerations](#security-considerations)

---

## Application Overview

The Email Inbox Cleaner is a Flask-based web application that uses Google's Gmail API and Mistral AI to automatically categorize and manage email inboxes. The application can scan thousands of emails, classify them using AI, and perform bulk operations like deletion, archiving, and labeling.

### Core Technologies
- **Backend**: Flask (Python 3.8+)
- **Authentication**: Google OAuth2 with Gmail API
- **AI Engine**: Mistral AI for email classification
- **Session Storage**: File-based pickle serialization
- **Frontend**: HTML5, CSS3, JavaScript with responsive design

---

## Architecture & Design

### System Architecture Diagram
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Web Browser   │◄──►│   Flask App     │◄──►│   Gmail API     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │   Mistral AI    │
                       └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │ Session Storage │
                       └─────────────────┘
```

### Directory Structure
```
email-cleaner/
├── app.py                 # Main Flask application
├── credentials.json       # Google OAuth credentials
├── requirements.txt       # Python dependencies
├── session_data/         # Session storage directory
├── static/
│   ├── css/
│   │   └── styles.css    # Application styling
│   └── img/
│       └── logo-icon.svg # Application logo
└── templates/
    ├── base.html         # Base template
    ├── dashboard.html    # Main dashboard
    ├── home.html         # Home page
    └── results.html      # Results display
```

---

## Authentication System

### OAuth2 Flow Implementation

The application uses Google OAuth2 with the Gmail API scope for secure email access:

```python
# OAuth2 Configuration
SCOPES = ['https://mail.google.com/']
TOKEN_FILE = 'token.pickle'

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
            if os.path.exists(TOKEN_FILE):
                os.remove(TOKEN_FILE)
            creds = None

    # Refresh or get new credentials
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                creds_bytes = pickle.dumps(creds)
                session['credentials'] = base64.b64encode(creds_bytes).decode()
            except Exception as e:
                print(f"Error refreshing token: {str(e)}")
                creds = None
                session.pop('credentials', None)
                if os.path.exists(TOKEN_FILE):
                    os.remove(TOKEN_FILE)
        else:
            session.pop('credentials', None)
            return None

        # Save refreshed credentials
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
```

### Login Route Handler

```python
@app.route('/login')
def login():
    """Handle Google OAuth login"""
    # Create flow instance to manage OAuth 2.0 Authorization Grant Flow
    flow = InstalledAppFlow.from_client_secrets_file(
        'credentials.json', scopes=SCOPES)
    
    # For Replit, use the proper public URL
    host = request.headers.get('X-Forwarded-Host', request.host)
    if ':' in host:
        host = host.split(':', 1)[0]
        
    proto = request.headers.get('X-Forwarded-Proto', 'https')
    redirect_uri = f"{proto}://{host}/oauth2callback"
    
    flow.redirect_uri = redirect_uri
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='false',  # Prevent scope mixing
        prompt='consent')                # Force fresh consent
    
    session['state'] = state
    return redirect(authorization_url)
```

### Callback Processing

```python
@app.route('/oauth2callback')
def oauth2callback():
    """Process OAuth2 callback from Google"""
    state = session.get('state')
    
    if not state:
        flash('Authorization failed: Invalid state', 'error')
        return redirect(url_for('index'))
    
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            'credentials.json', scopes=SCOPES)
            
        # Reconstruct redirect URI
        host = request.headers.get('X-Forwarded-Host', request.host)
        if ':' in host:
            host = host.split(':', 1)[0]
            
        proto = request.headers.get('X-Forwarded-Proto', 'https')
        redirect_uri = f"{proto}://{host}/oauth2callback"
        
        flow.redirect_uri = redirect_uri
        
        # Fetch OAuth 2.0 tokens
        authorization_response = request.url
        flow.fetch_token(authorization_response=authorization_response)
        
        # Store credentials
        credentials = flow.credentials
        
        # Validate received scopes
        if hasattr(credentials, 'scopes'):
            print(f"Received scopes: {credentials.scopes}")
            if not all(scope in credentials.scopes for scope in SCOPES):
                print("Warning: Did not receive all requested scopes")
        
        creds_bytes = pickle.dumps(credentials)
        session['credentials'] = base64.b64encode(creds_bytes).decode()
        
        # Save to file for persistence
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(credentials, token)
            
        flash('Successfully authenticated with Google', 'success')
        return redirect(url_for('dashboard'))
        
    except Exception as e:
        flash(f'Authentication error: {str(e)}', 'error')
        return redirect(url_for('index'))
```

---

## Email Processing Engine

### Email Retrieval Algorithm

The system uses a multi-stage approach to efficiently retrieve and process emails:

```python
def get_emails_batch(service, query, max_results=1000, batch_size=100):
    """Get emails in batches for efficient processing"""
    all_messages = []
    
    try:
        # Get message IDs first
        results = service.users().messages().list(
            userId='me', 
            q=query, 
            maxResults=max_results
        ).execute()
        
        messages = results.get('messages', [])
        
        if not messages:
            return []

        # Process messages in batches
        for i in range(0, len(messages), batch_size):
            batch = messages[i:i + batch_size]
            print(f"Processing batch {i//batch_size + 1}/{(len(messages) + batch_size - 1)//batch_size}")
            
            # Get detailed message info for batch
            batch_details = []
            for msg in batch:
                try:
                    message = service.users().messages().get(
                        userId='me', 
                        id=msg['id'],
                        format='full'
                    ).execute()
                    batch_details.append(message)
                    time.sleep(0.1)  # Rate limiting
                except Exception as e:
                    print(f"Error fetching message {msg['id']}: {str(e)}")
                    continue
            
            all_messages.extend(batch_details)
        
        return all_messages
        
    except Exception as e:
        print(f"Error in get_emails_batch: {str(e)}")
        return []
```

### Email Content Extraction

```python
def get_email_content(service, msg_id):
    """Extract subject and body from email message"""
    try:
        message = service.users().messages().get(userId='me', id=msg_id, format='full').execute()
        
        # Extract headers
        headers = message['payload'].get('headers', [])
        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
        sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown Sender')
        
        # Extract body
        body = ''
        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part['mimeType'] == 'text/plain' and 'data' in part['body']:
                    body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='ignore')
                    break
        elif message['payload']['mimeType'] == 'text/plain' and 'data' in message['payload']['body']:
            body = base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8', errors='ignore')
        
        return {
            'subject': subject,
            'sender': sender,
            'body': body[:500],  # Limit body for processing
            'snippet': message.get('snippet', '')
        }
        
    except Exception as e:
        print(f"Error extracting content for message {msg_id}: {str(e)}")
        return {
            'subject': 'Error loading',
            'sender': 'Unknown',
            'body': '',
            'snippet': ''
        }
```

---

## AI Classification System

### Mistral AI Integration

The application uses Mistral AI's language model for intelligent email categorization:

```python
def classify_email_with_mistral(subject, sender, body, snippet):
    """Use Mistral AI to classify email into categories"""
    try:
        # Initialize Mistral client
        client = MistralClient(api_key=os.getenv('MISTRAL_API_KEY'))
        
        # Prepare the prompt
        email_text = f"Subject: {subject}\nFrom: {sender}\nContent: {snippet}\nBody preview: {body[:200]}"
        
        prompt = f"""Classify this email into one of these categories: IMPORTANT, NEWSLETTER, PROMOTIONAL, SPAM

Email to classify:
{email_text}

Categories:
- IMPORTANT: Personal emails, work communications, urgent matters, financial statements, receipts
- NEWSLETTER: Subscribed newsletters, blogs, regular updates from legitimate sources
- PROMOTIONAL: Marketing emails, sales, deals, advertisements from legitimate companies
- SPAM: Suspicious emails, phishing attempts, obvious junk, unwanted promotional content

Respond with only the category name (IMPORTANT, NEWSLETTER, PROMOTIONAL, or SPAM)."""

        # Make API request
        messages = [
            ChatMessage(role="user", content=prompt)
        ]
        
        chat_response = client.chat(
            model="mistral-small-latest",
            messages=messages,
            temperature=0.1,  # Low temperature for consistent classification
            max_tokens=10     # We only need one word response
        )
        
        # Extract and validate category
        category = chat_response.choices[0].message.content.strip().upper()
        
        valid_categories = ['IMPORTANT', 'NEWSLETTER', 'PROMOTIONAL', 'SPAM']
        if category in valid_categories:
            return category
        else:
            print(f"Invalid category from AI: {category}")
            return classify_email_fallback(subject, sender, body, snippet)
            
    except Exception as e:
        print(f"Mistral AI classification failed: {str(e)}")
        # Fall back to keyword-based classification
        return classify_email_fallback(subject, sender, body, snippet)
```

### Fallback Classification Algorithm

When AI classification fails, the system uses a sophisticated keyword-based approach:

```python
def classify_email_fallback(subject, sender, body, snippet):
    """Fallback classification using keyword analysis"""
    
    # Combine all text for analysis
    text = f"{subject} {sender} {body} {snippet}".lower()
    
    # Spam indicators (highest priority)
    spam_keywords = [
        'congratulations you have won', 'click here now', 'act now', 'limited time offer',
        'free money', 'get paid', 'work from home', 'make money fast', 'viagra',
        'lottery winner', 'inheritance', 'nigerian prince', 'urgent response required',
        'verify your account immediately', 'suspended account', 'click to verify'
    ]
    
    # Promotional indicators
    promotional_keywords = [
        'sale', 'discount', 'offer', 'deal', 'promotion', 'coupon', 'save',
        'buy now', 'shop now', 'limited time', 'exclusive', 'special offer',
        'flash sale', 'clearance', 'black friday', 'cyber monday', 'promo code'
    ]
    
    # Newsletter indicators  
    newsletter_keywords = [
        'newsletter', 'weekly update', 'monthly digest', 'blog post',
        'unsubscribe', 'manage preferences', 'view in browser', 'forward to a friend',
        'latest news', 'featured article', 'this week in'
    ]
    
    # Important indicators
    important_keywords = [
        'receipt', 'invoice', 'payment', 'statement', 'confirmation',
        'appointment', 'meeting', 'deadline', 'urgent', 'important notice',
        'action required', 'security alert', 'password reset', 'account notification'
    ]
    
    # Domain analysis for additional context
    domain = sender.split('@')[-1].lower() if '@' in sender else ''
    
    # Known spam/promotional domains
    if any(spam_domain in domain for spam_domain in ['bit.ly', 'tinyurl.com', 'suspicious-domain.com']):
        return 'SPAM'
    
    # Financial and service domains (usually important)
    important_domains = ['paypal.com', 'amazon.com', 'apple.com', 'google.com', 'microsoft.com',
                        'bank', 'credit', 'financial', '.gov', '.edu']
    if any(imp_domain in domain for imp_domain in important_domains):
        if any(keyword in text for keyword in important_keywords):
            return 'IMPORTANT'
    
    # Classification logic with weighted scoring
    spam_score = sum(2 if keyword in text else 0 for keyword in spam_keywords)
    promotional_score = sum(1 if keyword in text else 0 for keyword in promotional_keywords)
    newsletter_score = sum(1 if keyword in text else 0 for keyword in newsletter_keywords)
    important_score = sum(2 if keyword in text else 0 for keyword in important_keywords)
    
    # Decision logic
    if spam_score >= 2:
        return 'SPAM'
    elif important_score >= 2:
        return 'IMPORTANT'
    elif newsletter_score >= 2:
        return 'NEWSLETTER'
    elif promotional_score >= 2:
        return 'PROMOTIONAL'
    else:
        # Default classification based on sender patterns
        if 'noreply' in sender or 'no-reply' in sender:
            return 'NEWSLETTER'
        else:
            return 'IMPORTANT'  # Conservative default
```

### Domain Intelligence System

The application includes advanced domain-based filtering for enhanced spam detection:

```python
def analyze_domain_patterns(emails):
    """Analyze domain patterns to identify potential spam sources"""
    domain_stats = {}
    
    for email in emails:
        sender = email.get('sender', '')
        if '@' in sender:
            domain = sender.split('@')[1].lower()
            
            if domain not in domain_stats:
                domain_stats[domain] = {
                    'total_emails': 0,
                    'opened_emails': 0,
                    'last_opened': None,
                    'subjects': []
                }
            
            stats = domain_stats[domain]
            stats['total_emails'] += 1
            stats['subjects'].append(email.get('subject', ''))
            
            # Check if email was read (this would require additional Gmail API calls)
            # For now, we'll use a heuristic based on email age
            
    # Identify domains with suspicious patterns
    suspicious_domains = []
    for domain, stats in domain_stats.items():
        # Flag domains with many emails but low engagement
        if stats['total_emails'] >= 10 and stats['opened_emails'] / stats['total_emails'] < 0.1:
            suspicious_domains.append(domain)
    
    return domain_stats, suspicious_domains
```

---

## Session Management

### File-based Session Storage

The application uses a sophisticated session management system to handle large datasets:

```python
SESSION_DIR = 'session_data'
os.makedirs(SESSION_DIR, exist_ok=True)

def save_session_data(key, data):
    """Save data to session file"""
    session_id = session.get('session_id')
    if not session_id:
        session_id = secrets.token_urlsafe(16)
        session['session_id'] = session_id
    
    filename = f"{SESSION_DIR}/{session_id}_{key}.pickle"
    try:
        with open(filename, 'wb') as f:
            pickle.dump(data, f)
    except Exception as e:
        print(f"Error saving session data: {str(e)}")

def load_session_data(key):
    """Load data from session file"""
    session_id = session.get('session_id')
    if not session_id:
        return None
        
    filename = f"{SESSION_DIR}/{session_id}_{key}.pickle"
    
    if not os.path.exists(filename):
        return None
        
    try:
        with open(filename, 'rb') as f:
            return pickle.load(f)
    except Exception as e:
        print(f"Error loading session data: {str(e)}")
        return None

def clear_session_files():
    """Clear all session files for current user"""
    session_id = session.get('session_id')
    if not session_id:
        return
        
    try:
        for f in os.listdir(SESSION_DIR):
            if f.startswith(f"{session_id}_"):
                os.remove(f"{SESSION_DIR}/{f}")
    except Exception as e:
        print(f"Error clearing session files: {str(e)}")
```

---

## Email Operations

### Bulk Email Management

The application provides comprehensive bulk operations with error handling and progress tracking:

```python
@app.route('/delete_emails', methods=['POST'])
def delete_emails():
    """Handle bulk email deletion with comprehensive error handling"""
    service = get_authenticated_service()
    if not service:
        flash('Please log in to access your Gmail account', 'error')
        return redirect(url_for('index'))
    
    try:
        # Get selected categories and actions
        data = request.get_json()
        categories = data.get('categories', [])
        action = data.get('action', 'trash')
        
        if not categories:
            return jsonify({'success': False, 'error': 'No categories selected'})
        
        # Load categorized emails from session
        categorized_emails = load_session_data('categorized_emails')
        if not categorized_emails:
            return jsonify({'success': False, 'error': 'No categorized emails found'})
        
        # Collect emails to process
        emails_to_process = []
        for category in categories:
            if category in categorized_emails:
                emails_to_process.extend(categorized_emails[category])
        
        if not emails_to_process:
            return jsonify({'success': False, 'error': 'No emails found in selected categories'})
        
        # Process emails in batches
        batch_size = 100
        success_count = 0
        error_count = 0
        errors = []
        
        for i in range(0, len(emails_to_process), batch_size):
            batch = emails_to_process[i:i + batch_size]
            
            # Prepare batch request
            message_ids = [email['id'] for email in batch]
            
            try:
                if action == 'delete_permanently':
                    # Permanently delete emails (requires full Gmail scope)
                    for msg_id in message_ids:
                        try:
                            service.users().messages().delete(userId='me', id=msg_id).execute()
                            success_count += 1
                            time.sleep(0.1)  # Rate limiting
                        except Exception as e:
                            error_count += 1
                            errors.append(f"Failed to delete message {msg_id}: {str(e)}")
                            
                elif action == 'trash':
                    # Move to trash (soft delete)
                    body = {'ids': message_ids}
                    result = service.users().messages().batchModify(
                        userId='me',
                        body={
                            'ids': message_ids,
                            'addLabelIds': ['TRASH']
                        }
                    ).execute()
                    success_count += len(message_ids)
                    
                elif action == 'archive':
                    # Archive emails
                    result = service.users().messages().batchModify(
                        userId='me',
                        body={
                            'ids': message_ids,
                            'removeLabelIds': ['INBOX']
                        }
                    ).execute()
                    success_count += len(message_ids)
                    
                elif action == 'mark_read':
                    # Mark as read
                    result = service.users().messages().batchModify(
                        userId='me',
                        body={
                            'ids': message_ids,
                            'removeLabelIds': ['UNREAD']
                        }
                    ).execute()
                    success_count += len(message_ids)
                
                # Progress update
                progress = min(100, int((i + batch_size) / len(emails_to_process) * 100))
                
            except Exception as e:
                error_count += len(message_ids)
                errors.append(f"Batch operation failed: {str(e)}")
        
        # Prepare response
        response = {
            'success': True,
            'processed': success_count + error_count,
            'success_count': success_count,
            'error_count': error_count,
            'action': action
        }
        
        if errors:
            response['errors'] = errors[:10]  # Limit error messages
        
        return jsonify(response)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Operation failed: {str(e)}'
        })
```

### Email Search and Filtering

```python
def build_gmail_query(email_count, days_old, additional_filters=None):
    """Build Gmail search query with sophisticated filtering"""
    
    # Base query for old emails
    query_parts = []
    
    if days_old > 0:
        # Calculate date threshold
        threshold_date = datetime.now() - timedelta(days=days_old)
        date_str = threshold_date.strftime('%Y/%m/%d')
        query_parts.append(f'before:{date_str}')
    
    # Exclude important system emails
    exclude_labels = ['-label:important', '-from:security-noreply@google.com', 
                     '-from:no-reply@accounts.google.com']
    query_parts.extend(exclude_labels)
    
    # Add custom filters if provided
    if additional_filters:
        if isinstance(additional_filters, list):
            query_parts.extend(additional_filters)
        else:
            query_parts.append(additional_filters)
    
    # Focus on promotional and newsletter content
    promotional_indicators = [
        'has:attachment OR subject:sale OR subject:deal OR subject:offer',
        'OR from:marketing OR from:newsletter OR from:noreply'
    ]
    
    # Combine all parts
    final_query = ' '.join(query_parts)
    
    # Add promotional indicators with OR logic
    if promotional_indicators:
        final_query += ' (' + ' '.join(promotional_indicators) + ')'
    
    return final_query
```

---

## Web Interface

### Frontend Architecture

The application uses a responsive web interface built with HTML5, CSS3, and vanilla JavaScript:

```html
<!-- Base Template Structure -->
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Email Inbox Cleaner{% endblock %}</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/styles.css') }}">
    <link rel="icon" href="{{ url_for('static', filename='img/logo-icon.svg') }}" type="image/svg+xml">
</head>
<body>
    <nav class="navbar">
        <div class="nav-content">
            <div class="nav-brand">
                <img src="{{ url_for('static', filename='img/logo-icon.svg') }}" alt="Logo" class="logo">
                <span class="brand-text">Email Cleaner</span>
            </div>
            
            <div class="nav-links">
                {% if session.get('credentials') %}
                    <a href="{{ url_for('dashboard') }}" class="nav-link">Dashboard</a>
                    <a href="{{ url_for('logout') }}" class="nav-link logout-btn">Logout</a>
                {% else %}
                    <a href="{{ url_for('login') }}" class="nav-link login-btn">Login</a>
                {% endif %}
            </div>
        </div>
    </nav>

    <main class="main-content">
        <!-- Flash messages -->
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                <div class="flash-messages">
                    {% for category, message in messages %}
                        <div class="alert alert-{{ category }}">{{ message }}</div>
                    {% endfor %}
                </div>
            {% endif %}
        {% endwith %}

        {% block content %}{% endblock %}
    </main>

    <script>
        // Auto-hide flash messages
        setTimeout(function() {
            const alerts = document.querySelectorAll('.alert');
            alerts.forEach(alert => {
                alert.style.opacity = '0';
                setTimeout(() => alert.remove(), 300);
            });
        }, 5000);
    </script>
</body>
</html>
```

### Dashboard Interface

```html
<!-- Dashboard Template -->
{% extends "base.html" %}

{% block content %}
<div class="dashboard-container">
    <div class="dashboard-header">
        <h1>Email Inbox Cleaner</h1>
        <p class="subtitle">Clean up your inbox with AI-powered email categorization</p>
    </div>

    <div class="scan-section">
        <div class="config-panel">
            <h2>Scan Configuration</h2>
            <form id="scanForm" method="POST" action="{{ url_for('scan_emails') }}">
                <div class="form-group">
                    <label for="email_count">Number of emails to scan:</label>
                    <input type="number" id="email_count" name="email_count" 
                           value="{{ email_count }}" min="50" max="5000" step="50">
                </div>
                
                <div class="form-group">
                    <label for="days_old">Only scan emails older than (days):</label>
                    <input type="number" id="days_old" name="days_old" 
                           value="{{ days_old }}" min="1" max="365">
                </div>
                
                <button type="submit" class="btn btn-primary" id="scanBtn">
                    <span class="btn-text">Start Scanning</span>
                    <span class="btn-loader" style="display: none;">Scanning...</span>
                </button>
            </form>
        </div>
    </div>

    <!-- Progress indicator -->
    <div id="progressSection" class="progress-section" style="display: none;">
        <h3>Scanning Progress</h3>
        <div class="progress-bar">
            <div id="progressFill" class="progress-fill"></div>
        </div>
        <p id="progressText">Initializing scan...</p>
    </div>

    <!-- Results section -->
    {% if categorized_emails %}
    <div class="results-section">
        <h2>Email Categories</h2>
        <div class="categories-grid">
            {% for category, emails in categorized_emails.items() %}
                {% if emails %}
                <div class="category-card">
                    <div class="category-header">
                        <h3 class="category-title {{ category.lower() }}">
                            {{ category.replace('_', ' ').title() }}
                        </h3>
                        <span class="email-count">{{ emails|length }} emails</span>
                    </div>
                    
                    <div class="category-actions">
                        <button class="btn btn-sm" onclick="previewCategory('{{ category }}')">
                            Preview
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="selectCategory('{{ category }}')">
                            Select for Action
                        </button>
                    </div>
                </div>
                {% endif %}
            {% endfor %}
        </div>
        
        <div class="bulk-actions">
            <h3>Bulk Actions</h3>
            <div id="selectedCategories" class="selected-categories"></div>
            
            <div class="action-buttons">
                <button class="btn btn-warning" onclick="performBulkAction('trash')">
                    Move to Trash
                </button>
                <button class="btn btn-danger" onclick="performBulkAction('delete_permanently')">
                    Delete Permanently
                </button>
                <button class="btn btn-secondary" onclick="performBulkAction('archive')">
                    Archive
                </button>
            </div>
        </div>
    </div>
    {% endif %}
</div>

<script>
// Frontend JavaScript for dynamic interactions
let selectedCategories = new Set();

function selectCategory(category) {
    if (selectedCategories.has(category)) {
        selectedCategories.delete(category);
    } else {
        selectedCategories.add(category);
    }
    updateSelectedDisplay();
}

function updateSelectedDisplay() {
    const container = document.getElementById('selectedCategories');
    container.innerHTML = '';
    
    selectedCategories.forEach(category => {
        const badge = document.createElement('span');
        badge.className = 'category-badge';
        badge.textContent = category.replace('_', ' ').title();
        badge.onclick = () => selectCategory(category);
        container.appendChild(badge);
    });
}

function performBulkAction(action) {
    if (selectedCategories.size === 0) {
        alert('Please select at least one category');
        return;
    }
    
    const confirmMessage = action === 'delete_permanently' 
        ? 'Are you sure you want to permanently delete these emails? This cannot be undone!'
        : `Are you sure you want to ${action.replace('_', ' ')} these emails?`;
        
    if (!confirm(confirmMessage)) return;
    
    // Show loading state
    const actionButtons = document.querySelectorAll('.action-buttons button');
    actionButtons.forEach(btn => btn.disabled = true);
    
    fetch('/delete_emails', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            categories: Array.from(selectedCategories),
            action: action
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert(`Successfully processed ${data.success_count} emails`);
            location.reload(); // Refresh to show updated counts
        } else {
            alert(`Error: ${data.error}`);
        }
    })
    .catch(error => {
        alert('Network error occurred');
        console.error('Error:', error);
    })
    .finally(() => {
        actionButtons.forEach(btn => btn.disabled = false);
    });
}

// Form submission handling
document.getElementById('scanForm').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const scanBtn = document.getElementById('scanBtn');
    const btnText = scanBtn.querySelector('.btn-text');
    const btnLoader = scanBtn.querySelector('.btn-loader');
    
    // Show loading state
    btnText.style.display = 'none';
    btnLoader.style.display = 'inline';
    scanBtn.disabled = true;
    
    // Show progress section
    document.getElementById('progressSection').style.display = 'block';
    
    // Submit form
    this.submit();
});
</script>
{% endblock %}
```

---

## Error Handling & Rate Limiting

### Comprehensive Error Management

```python
def handle_api_errors(func):
    """Decorator for handling Gmail API errors"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except HttpError as error:
            error_details = json.loads(error.content.decode('utf-8'))
            error_code = error_details.get('error', {}).get('code')
            error_message = error_details.get('error', {}).get('message', 'Unknown error')
            
            if error_code == 403:
                if 'rate limit' in error_message.lower():
                    print("Rate limit exceeded, implementing backoff strategy")
                    time.sleep(60)  # Wait 1 minute
                    return func(*args, **kwargs)  # Retry once
                elif 'scope' in error_message.lower():
                    print("Insufficient scope, redirecting to re-authentication")
                    session.pop('credentials', None)
                    return None
            elif error_code == 401:
                print("Authentication failed, clearing credentials")
                session.pop('credentials', None)
                return None
            elif error_code == 404:
                print(f"Resource not found: {error_message}")
                return None
            
            print(f"API Error {error_code}: {error_message}")
            return None
            
        except Exception as e:
            print(f"Unexpected error in {func.__name__}: {str(e)}")
            return None
    
    return wrapper

@handle_api_errors
def get_email_safe(service, msg_id):
    """Safely retrieve email with error handling"""
    return service.users().messages().get(userId='me', id=msg_id, format='full').execute()
```

### Rate Limiting Implementation

```python
class RateLimiter:
    """Simple rate limiter for API calls"""
    def __init__(self, max_calls_per_minute=250):
        self.max_calls = max_calls_per_minute
        self.calls = []
    
    def wait_if_needed(self):
        """Wait if we're approaching rate limits"""
        now = time.time()
        
        # Remove calls older than 1 minute
        self.calls = [call_time for call_time in self.calls if now - call_time < 60]
        
        # If we're at the limit, wait
        if len(self.calls) >= self.max_calls:
            sleep_time = 60 - (now - self.calls[0])
            if sleep_time > 0:
                print(f"Rate limit approached, sleeping for {sleep_time:.1f} seconds")
                time.sleep(sleep_time)
        
        # Record this call
        self.calls.append(now)

# Global rate limiter instance
gmail_rate_limiter = RateLimiter()

def make_gmail_api_call(func, *args, **kwargs):
    """Make a Gmail API call with rate limiting"""
    gmail_rate_limiter.wait_if_needed()
    return func(*args, **kwargs)
```

---

## Security Considerations

### Data Protection

```python
# Environment variable management
from dotenv import load_dotenv
load_dotenv()

# Secure session configuration
app.secret_key = os.getenv('FLASK_SECRET_KEY', secrets.token_urlsafe(32))
app.config['SESSION_COOKIE_SECURE'] = True  # HTTPS only
app.config['SESSION_COOKIE_HTTPONLY'] = True  # No JavaScript access
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # CSRF protection

# Input validation
def validate_email_count(count):
    """Validate email count parameter"""
    try:
        count = int(count)
        if count < 1 or count > 10000:
            return 100  # Default safe value
        return count
    except (ValueError, TypeError):
        return 100

def validate_days_old(days):
    """Validate days old parameter"""
    try:
        days = int(days)
        if days < 0 or days > 3650:  # Max 10 years
            return 30  # Default safe value
        return days
    except (ValueError, TypeError):
        return 30

# Sanitize user inputs
import html
def sanitize_input(text):
    """Sanitize user input to prevent XSS"""
    if not text:
        return ""
    return html.escape(str(text)[:1000])  # Limit length and escape HTML
```

### OAuth Security

```python
# State parameter validation
def generate_secure_state():
    """Generate secure state parameter for OAuth"""
    return secrets.token_urlsafe(32)

def validate_state(received_state):
    """Validate OAuth state parameter"""
    expected_state = session.get('state')
    if not expected_state or not received_state:
        return False
    return secrets.compare_digest(expected_state, received_state)

# Scope validation
def validate_oauth_scopes(credentials):
    """Ensure received OAuth scopes match requirements"""
    if not hasattr(credentials, 'scopes'):
        return False
    
    required_scopes = set(SCOPES)
    received_scopes = set(credentials.scopes)
    
    return required_scopes.issubset(received_scopes)
```

---

## Performance Optimization

### Email Processing Optimization

```python
def optimize_email_processing():
    """Performance optimization strategies"""
    
    # 1. Batch Processing
    BATCH_SIZE = 100  # Process emails in batches
    
    # 2. Parallel Processing (for large datasets)
    from concurrent.futures import ThreadPoolExecutor
    
    def process_email_batch_parallel(email_batch):
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for email in email_batch:
                future = executor.submit(classify_email_with_mistral, 
                                       email['subject'], email['sender'], 
                                       email['body'], email['snippet'])
                futures.append((email, future))
            
            results = []
            for email, future in futures:
                try:
                    category = future.result(timeout=30)
                    email['category'] = category
                    results.append(email)
                except Exception as e:
                    print(f"Error processing email: {e}")
                    email['category'] = 'ERROR'
                    results.append(email)
            
            return results
    
    # 3. Caching Strategy
    def cache_classification_results():
        """Cache classification results to avoid re-processing"""
        cache_file = f"{SESSION_DIR}/classification_cache.pickle"
        
        def get_cache():
            if os.path.exists(cache_file):
                try:
                    with open(cache_file, 'rb') as f:
                        return pickle.load(f)
                except:
                    return {}
            return {}
        
        def save_cache(cache_data):
            try:
                with open(cache_file, 'wb') as f:
                    pickle.dump(cache_data, f)
            except Exception as e:
                print(f"Error saving cache: {e}")
        
        return get_cache, save_cache

# Memory optimization for large email sets
def process_emails_memory_efficient(emails, batch_size=500):
    """Process emails in memory-efficient batches"""
    for i in range(0, len(emails), batch_size):
        batch = emails[i:i + batch_size]
        yield process_email_batch(batch)
        # Force garbage collection between batches
        import gc
        gc.collect()
```

---

## Configuration & Deployment

### Environment Setup

```python
# Required environment variables
REQUIRED_ENV_VARS = [
    'MISTRAL_API_KEY',      # Mistral AI API key
    'FLASK_SECRET_KEY',     # Flask session secret
]

def validate_environment():
    """Validate required environment variables"""
    missing_vars = []
    for var in REQUIRED_ENV_VARS:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        raise EnvironmentError(f"Missing required environment variables: {missing_vars}")

# Application initialization
def create_app():
    """Application factory pattern"""
    app = Flask(__name__)
    
    # Validate environment
    validate_environment()
    
    # Configure Flask
    app.secret_key = os.getenv('FLASK_SECRET_KEY')
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max request size
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
    
    # Initialize directories
    os.makedirs(SESSION_DIR, exist_ok=True)
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False)
```

### Google Cloud Console Configuration

1. **Create Google Cloud Project**
   - Go to Google Cloud Console
   - Create new project: "inbox-cleaner"
   - Enable Gmail API

2. **Configure OAuth Consent Screen**
   - Set application name: "Email Inbox Cleaner"
   - Add scopes: `https://mail.google.com/`
   - Add test users (for development)

3. **Create OAuth2 Credentials**
   - Create Web Application credentials
   - Add authorized redirect URIs:
     - `https://your-replit-url.repl.dev/oauth2callback`
   - Download credentials.json

4. **API Quotas and Limits**
   - Gmail API: 250 quota units per user per 100 seconds
   - Daily quota: 1,000,000,000 quota units per day
   - Implement rate limiting accordingly

---

## Troubleshooting Guide

### Common Issues and Solutions

1. **Authentication Errors**
   ```python
   # Clear all authentication data
   def reset_authentication():
       session.clear()
       if os.path.exists(TOKEN_FILE):
           os.remove(TOKEN_FILE)
       clear_session_files()
   ```

2. **Rate Limit Exceeded**
   ```python
   # Implement exponential backoff
   def exponential_backoff_retry(func, max_retries=3):
       for attempt in range(max_retries):
           try:
               return func()
           except HttpError as e:
               if e.resp.status == 429:  # Rate limit
                   wait_time = (2 ** attempt) * 60  # 1min, 2min, 4min
                   print(f"Rate limited, waiting {wait_time}s")
                   time.sleep(wait_time)
               else:
                   raise
       raise Exception("Max retries exceeded")
   ```

3. **Memory Issues with Large Email Sets**
   ```python
   # Process emails in chunks
   def process_large_email_set(emails, chunk_size=1000):
       for i in range(0, len(emails), chunk_size):
           chunk = emails[i:i + chunk_size]
           process_email_chunk(chunk)
           # Clear memory
           del chunk
           gc.collect()
   ```

4. **API Quota Management**
   ```python
   # Monitor API usage
   def track_api_usage():
       usage_file = 'api_usage.json'
       
       def log_api_call(endpoint, quota_cost):
           usage_data = load_usage_data()
           today = datetime.now().date().isoformat()
           
           if today not in usage_data:
               usage_data[today] = {'total': 0, 'endpoints': {}}
           
           usage_data[today]['total'] += quota_cost
           usage_data[today]['endpoints'][endpoint] = \
               usage_data[today]['endpoints'].get(endpoint, 0) + quota_cost
           
           save_usage_data(usage_data)
       
       return log_api_call
   ```

---

This comprehensive guide covers every aspect of the Email Inbox Cleaner application, from authentication and AI classification to bulk operations and error handling. The modular architecture ensures scalability, while the comprehensive error handling and rate limiting provide reliability for production use.