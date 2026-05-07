import os
import random
import subprocess
import time

import keyboard
import pyautogui
import pygetwindow as gw
from PIL import Image


class DesktopSender:
    def __init__(self, speed=5):
        self.speed = speed  # 1-10
        pyautogui.FAILSAFE = True

    def _convert_image(self, img_path):
        try:
            temp = os.path.join(os.path.dirname(img_path), "wa_temp_v3.jpg")
            with Image.open(img_path) as img:
                img.convert("RGB").save(temp, "JPEG")
            return temp
        except Exception:
            return img_path

    def _copy_image_to_clipboard(self, img_path):
        abs_p = os.path.abspath(img_path)
        script = """
param([string]$ImagePath)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Image]::FromFile($ImagePath)
try {
    [System.Windows.Forms.Clipboard]::SetImage($img)
} finally {
    $img.Dispose()
}
"""
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", script, abs_p],
            check=True,
            capture_output=True,
            text=True,
        )

    def _launch_chat(self, phone):
        os.startfile(f"whatsapp://send?phone={phone}")

    def _focus_whatsapp_window(self, timeout=15):
        deadline = time.time() + timeout
        while time.time() < deadline:
            windows = [window for window in gw.getWindowsWithTitle("WhatsApp") if window.title]
            if windows:
                window = windows[0]
                try:
                    if window.isMinimized:
                        window.restore()
                    window.activate()
                    time.sleep(1)
                    return window
                except Exception:
                    time.sleep(0.5)
            time.sleep(0.5)
        raise RuntimeError("WhatsApp Desktop window did not become ready in time")

    def _clear_current_input(self):
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.2)
        keyboard.press_and_release("backspace")
        time.sleep(0.2)

    def _human_typing(self, text):
        delay = (11 - self.speed) * 0.01
        for char in text:
            keyboard.write(char)
            time.sleep(random.uniform(delay, delay * 2))

    def send_message(self, phone, message, image_path=None, media_delay=4):
        temp_image = None
        try:
            self._launch_chat(phone)
            time.sleep(5)
            self._focus_whatsapp_window()

            if image_path and os.path.exists(image_path):
                temp_image = self._convert_image(image_path)
                self._copy_image_to_clipboard(temp_image)
                time.sleep(1)
                pyautogui.hotkey("ctrl", "v")
                time.sleep(media_delay)
                self._clear_current_input()
                self._human_typing(message)
                time.sleep(1)
                keyboard.press_and_release("enter")
                time.sleep(2)
            else:
                self._clear_current_input()
                self._human_typing(message)
                time.sleep(1)
                keyboard.press_and_release("enter")
                time.sleep(1.5)
            return True
        except Exception:
            return False
        finally:
            if temp_image and temp_image != image_path and os.path.exists(temp_image):
                try:
                    os.remove(temp_image)
                except OSError:
                    pass

    def close(self):
        return None
