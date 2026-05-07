# WhatsApp Bulk Messenger

## Setup
1. Fill `contacts.csv` with your recipient data.
2. `Phone_Number`: Include country code (e.g., 919876543210).
3. `Image_Path`: Use the full path (e.g., `D:\Images\logo.png`) or leave blank for text-only.
4. `Message_Template`: Use `{Name}` to personalize each message.

## Modes
*   **Web Mode (1):** Uses Selenium. You can use your computer while it runs (just keep the Chrome window visible).
*   **Desktop Mode (2):** Uses PyAutoGUI. **DO NOT** use your mouse/keyboard while it runs.

## Anti-Ban Features
*   **Random Delays:** 20-45 seconds between messages.
*   **Human Typing:** Characters are typed one-by-one.
*   **Batch Pausing:** 30-minute pause after 30 messages.
*   **Status Tracking:** Updates CSV in real-time. If it stops, just restart—it will pick up from where it left off.
