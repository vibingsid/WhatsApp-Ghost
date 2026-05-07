import time
import random
import tracker
from web_sender import WebSender
from desktop_sender import DesktopSender

def run_campaign(mode='web', batch_size=30, pause_minutes=30):
    """Main loop to run the bulk messaging campaign."""
    tracker.initialize_tracker()
    pending = tracker.get_pending_contacts()
    
    if not pending:
        print("No pending contacts found in contacts.csv.")
        return

    print(f"Starting campaign in {mode} mode...")
    print(f"Found {len(pending)} pending contacts.")
    
    if mode == 'desktop':
        sender = DesktopSender()
    else:
        sender = WebSender(browser_mode='system' if mode == 'system' else 'ghost')

    count = 0
    try:
        for contact in pending:
            phone = contact['Phone_Number']
            name = contact['Name']
            image = contact['Image_Path']
            template = contact['Message_Template']
            
            # 1. Anti-Ban: Human delay before every message
            delay = random.randint(20, 45)
            print(f"[{count+1}/{len(pending)}] Waiting {delay}s before sending to {phone} ({name})...")
            time.sleep(delay)
            
            # 2. Call the sender
            # Note: image_path from CSV could be NaN/None, handle it.
            image_path = None if (isinstance(image, float) or not image) else str(image)
            
            message = str(template).replace("{Name}", str(name))
            status = sender.send_message(phone, message, image_path)
            
            # 3. Update Tracker
            tracker.update_contact_status(phone, status)
            print(f"Status for {phone}: {status}")
            
            count += 1
            
            # 4. Anti-Ban: Batch pausing
            if count % batch_size == 0 and count < len(pending):
                print(f"Batch size {batch_size} reached. Pausing for {pause_minutes} minutes...")
                time.sleep(pause_minutes * 60)
                
    except KeyboardInterrupt:
        print("Campaign paused by user.")
    except Exception as e:
        print(f"Campaign stopped due to error: {e}")
    finally:
        if hasattr(sender, "close"):
            sender.close()
        print("Campaign finished.")

if __name__ == "__main__":
    print("WhatsApp Bulk Messenger")
    print("-----------------------")
    print("1. Web Mode (Selenium - Recommended)")
    print("2. Desktop Mode (PyAutoGUI)")
    choice = input("Select mode (1/2): ")
    
    mode = 'system' if choice == '1' else 'desktop'
    run_campaign(mode=mode)
