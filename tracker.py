import pandas as pd
import os
from datetime import datetime

CSV_FILE = 'contacts.csv'

def initialize_tracker():
    """Creates the CSV file with headers if it doesn't exist."""
    if not os.path.exists(CSV_FILE):
        df = pd.DataFrame(columns=['Phone_Number', 'Name', 'Image_Path', 'Message_Template', 'Status', 'Timestamp'])
        # Add a sample row for user guidance
        sample_data = {
            'Phone_Number': ['919876543210'],
            'Name': ['Test Contact'],
            'Image_Path': ['sample_image.jpg'],
            'Message_Template': ['Hi {Name}, this is a test message.'],
            'Status': ['Pending'],
            'Timestamp': ['']
        }
        df = pd.concat([df, pd.DataFrame(sample_data)], ignore_index=True)
        df.to_csv(CSV_FILE, index=False)
        print(f"Created {CSV_FILE} with sample data.")

def get_pending_contacts():
    """Returns a list of contacts with 'Pending' status."""
    if not os.path.exists(CSV_FILE):
        return []
    df = pd.read_csv(CSV_FILE, dtype={'Phone_Number': str})
    return df[df['Status'] == 'Pending'].to_dict('records')

def update_contact_status(phone_number, status):
    """Updates the status and timestamp for a given phone number."""
    df = pd.read_csv(CSV_FILE, dtype={'Phone_Number': str})
    mask = df['Phone_Number'] == str(phone_number)
    df.loc[mask, 'Status'] = status
    df.loc[mask, 'Timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    df.to_csv(CSV_FILE, index=False)

if __name__ == "__main__":
    initialize_tracker()
