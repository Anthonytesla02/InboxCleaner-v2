import os
import base64
import json
import pickle
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

# Configuration
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
TOKEN_FILE = 'token.pickle'
PORT = 5000  # Same port as Flask app to allow callback


def get_authenticated_service():
    creds = None

    # Load existing token if available
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)

    # If no valid credentials, refresh or get new ones
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Get credentials from encoded_creds.txt file
            with open('encoded_creds.txt', 'r') as f:
                encoded_creds = f.read().strip()
            
            try:
                credentials_json = base64.b64decode(encoded_creds).decode('utf-8')
                credentials_dict = json.loads(credentials_json)
            except Exception as e:
                print(f"Error decoding credentials: {e}")
                # Fallback to direct credentials.json file if decode fails
                with open('credentials.json', 'r') as f:
                    credentials_dict = json.load(f)

            # Create flow from decoded credentials
            flow = InstalledAppFlow.from_client_config(credentials_dict,
                                                       scopes=SCOPES)
            creds = flow.run_local_server(port=PORT)

        # Save the credentials for next run
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)

    return build('gmail', 'v1', credentials=creds)


def clean_inbox(service, days_old=30):
    query = f"older_than:{days_old}d"
    results = service.users().messages().list(userId='me', q=query).execute()

    messages = results.get('messages', [])

    for message in messages:
        service.users().messages().trash(userId='me',
                                         id=message['id']).execute()
        print(f"Trashed message: {message['id']}")


if __name__ == '__main__':
    service = get_authenticated_service()
    clean_inbox(service, days_old=30)
