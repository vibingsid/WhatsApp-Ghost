import os
import random
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class WebSender:
    def __init__(self, browser_mode="ghost"):
        self.driver = None
        chrome_options = Options()
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])

        if browser_mode == "system":
            profile_dir = os.path.join(
                os.environ.get("USERPROFILE"),
                "AppData",
                "Local",
                "Google",
                "Chrome",
                "User Data",
            )
        else:
            profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_profile")

        chrome_options.add_argument(f"--user-data-dir={profile_dir}")
        chrome_options.add_argument("--profile-directory=Default")
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--no-sandbox")

        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.get("https://web.whatsapp.com")
        except Exception as exc:
            raise Exception(f"Failed to launch Chrome: {exc}")

    def _human_typing(self, element, text):
        for char in text:
            element.send_keys(char)
            if random.random() > 0.98:
                time.sleep(random.uniform(0.5, 1.5))
            time.sleep(random.uniform(0.02, 0.08))

    def _simulate_human_activity(self):
        try:
            self.driver.execute_script("window.scrollBy(0, 200);")
            time.sleep(1)
            self.driver.execute_script("window.scrollBy(0, -200);")
        except Exception:
            pass

    def _wait_for_visible_textbox(self, wait):
        def _resolver(driver):
            return driver.execute_script(
                """
const selectors = [
  "div[contenteditable='true'][role='textbox']",
  "div[contenteditable='true'][data-tab]"
];
const nodes = [...document.querySelectorAll(selectors.join(","))];
const visible = nodes.filter((el) => {
  const style = window.getComputedStyle(el);
  const rect = el.getBoundingClientRect();
  return style.display !== "none" &&
    style.visibility !== "hidden" &&
    rect.width > 0 &&
    rect.height > 0;
});
return visible.at(-1) || null;
"""
            )

        return wait.until(_resolver)

    def _clear_input(self, element):
        element.click()
        time.sleep(0.2)
        element.send_keys(Keys.CONTROL, "a")
        time.sleep(0.2)
        element.send_keys(Keys.DELETE)
        time.sleep(0.2)

    def _wait_for_send_button(self, wait):
        selectors = (
            "//button[@aria-label='Send']"
            "|//div[@role='button' and @aria-label='Send']"
            "|//span[@data-icon='send']/ancestor::*[@role='button'][1]"
            "|//span[@data-icon='send']/ancestor::button[1]"
        )
        return wait.until(EC.element_to_be_clickable((By.XPATH, selectors)))

    def send_message(self, phone, message, image_path=None, media_delay=5):
        try:
            if random.random() > 0.8:
                self._simulate_human_activity()

            self.driver.get(f"https://web.whatsapp.com/send?phone={phone}")
            wait = WebDriverWait(self.driver, 45)

            if image_path and os.path.exists(image_path):
                attach = wait.until(
                    EC.element_to_be_clickable(
                        (
                            By.XPATH,
                            "//div[@title='Attach']|//button[@title='Attach']|//*[@aria-label='Attach']",
                        )
                    )
                )
                attach.click()
                time.sleep(random.uniform(1, 2))

                file_input = wait.until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//input[@type='file' and not(@disabled)]")
                    )
                )
                file_input.send_keys(os.path.abspath(image_path))

                time.sleep(media_delay + random.uniform(1, 2))
                caption_box = self._wait_for_visible_textbox(wait)
                self._clear_input(caption_box)
                if message:
                    self._human_typing(caption_box, message)
                    time.sleep(random.uniform(0.5, 1.5))

                send_button = self._wait_for_send_button(wait)
                self.driver.execute_script("arguments[0].click();", send_button)
                time.sleep(2)
            else:
                text_box = self._wait_for_visible_textbox(wait)
                self._clear_input(text_box)
                self._human_typing(text_box, message)
                time.sleep(random.uniform(1, 2))
                text_box.send_keys(Keys.ENTER)

            return True
        except Exception:
            return False

    def close(self):
        if self.driver:
            self.driver.quit()
