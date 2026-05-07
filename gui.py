import csv
import datetime
import os
import random
import threading
import time

import customtkinter as ctk
import pandas as pd
from tkinter import filedialog, messagebox

from desktop_sender import DesktopSender
from settings_manager import (
    is_duplicate,
    load_config,
    load_segments,
    load_templates,
    log_sent,
    save_config,
    save_segments,
    save_templates,
)
from web_sender import WebSender

BROWSER_LABELS = {
    "system": "Web WhatsApp (system Chrome)",
    "ghost": "Web WhatsApp (ghost profile)",
    "desktop": "Desktop WhatsApp",
}

LABEL_TO_BROWSER = {label: mode for mode, label in BROWSER_LABELS.items()}
PLACEHOLDERS = ["{Name}", "{City}", "{Offer}", "{Coupon}", "{Link}", "{Phone_Number}"]
SYSTEM_COLUMNS = {
    "Phone_Number",
    "Name",
    "Image_Path",
    "Message_Template",
    "Status",
    "Timestamp",
    "Tag",
    "Reply_Outcome",
    "Follow_Up_Date",
    "Last_Sent_At",
    "Last_Template",
    "Attempt_Count",
}
PLAYBOOK_SETTINGS = {
    "Festival Offer": {"wait_min": 30, "wait_max": 55, "image_delay": 8},
    "New Arrival": {"wait_min": 25, "wait_max": 45, "image_delay": 8},
    "Follow Up": {"wait_min": 35, "wait_max": 65, "image_delay": 6},
    "Payment Reminder": {"wait_min": 45, "wait_max": 75, "image_delay": 5},
    "Referral Push": {"wait_min": 35, "wait_max": 60, "image_delay": 6},
    "Restock Alert": {"wait_min": 30, "wait_max": 50, "image_delay": 6},
    "Coupon Push": {"wait_min": 30, "wait_max": 50, "image_delay": 7},
    "Follow Up - 24h": {"wait_min": 35, "wait_max": 60, "image_delay": 6},
}
PLAYBOOK_COPY = {
    "Festival Offer": "Seasonal or festive promotion with image + CTA.",
    "New Arrival": "Fresh stock / catalog push for warm or recent contacts.",
    "Follow Up": "Gentle business follow-up for recent interest.",
    "Payment Reminder": "Low-risk reminder for existing buyers.",
    "Referral Push": "Free organic growth via referrals and word of mouth.",
    "Restock Alert": "Re-engage people who previously asked for the item.",
    "Coupon Push": "Offer-specific push using {Coupon}, {Offer}, or {Link}.",
    "Follow Up - 24h": "Short-timing follow-up queue for warm leads.",
}
SESSION_REPORT = "session_report.csv"


class GhostApexV4(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.templates = load_templates()
        self.segments = load_segments()

        self.title("GHOST APEX v5.0 - BUSINESS OPERATIONS CONSOLE")
        self.geometry("1600x1020")
        ctk.set_appearance_mode("Dark")

        self.loaded_path = None
        self.master_df = None
        self.active_df = None
        self.running = False
        self.paused = threading.Event()
        self.paused.set()
        self.image_path = None
        self.current_idx = 0
        self.events = []
        self.active_segment_name = "All Contacts"

        self.stats = {"Success": 0, "Failed": 0, "Duplicates": 0}
        self.quotes = [
            "Simple systems beat fancy chaos.",
            "Free local promotion works best with consistency.",
            "Warm follow-ups are often the highest ROI messages.",
            "A clean audience beats a bigger audience.",
            "Preview first, send second, scale third.",
        ]

        self.grid_columnconfigure(1, weight=5)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_container()
        self._build_right_rail()
        self._add_event("Business console ready.")
        self.update_quote()
        self._refresh_all_views()

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color="#14191F")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(self.sidebar, text="GHOST APEX", font=("Impact", 28), text_color="#41B3A2").pack(pady=(22, 4))
        ctk.CTkLabel(self.sidebar, text="BUSINESS OPERATIONS CONSOLE", font=("Arial", 10), text_color="#92A8B3").pack()

        nav_items = [
            ("OVERVIEW", "overview"),
            ("CAMPAIGN DESK", "campaign"),
            ("AUDIENCE", "audience"),
            ("PLAYBOOKS", "playbooks"),
            ("SETTINGS", "settings"),
        ]
        for label, frame_name in nav_items:
            ctk.CTkButton(
                self.sidebar,
                text=label,
                fg_color="transparent",
                hover_color="#1D2730",
                anchor="w",
                command=lambda name=frame_name: self.show_frame(name),
            ).pack(fill="x", padx=14, pady=6)

        ctk.CTkLabel(self.sidebar, text="SAFETY + DELIVERY", font=("Arial", 12, "bold"), text_color="#F7B267").pack(pady=(22, 6))
        self.shield_sw = ctk.CTkSwitch(self.sidebar, text="Shield Active", progress_color="#2ECC71")
        self.shield_sw.select()
        self.shield_sw.pack(pady=10)

        ctk.CTkLabel(self.sidebar, text="Intensity:", font=("Arial", 11)).pack()
        self.int_menu = ctk.CTkOptionMenu(self.sidebar, values=["Safe", "Normal", "Aggressive"], fg_color="#2B3A42")
        self.int_menu.set(self.config.get("intensity", "Safe"))
        self.int_menu.pack(pady=5, padx=16)

    def _build_container(self):
        self.container = ctk.CTkFrame(self, fg_color="#10151A")
        self.container.grid(row=0, column=1, sticky="nsew", padx=(12, 8), pady=10)
        self.container.grid_columnconfigure(0, weight=1)
        self.frames = {}
        self._build_overview_frame()
        self._build_campaign_frame()
        self._build_audience_frame()
        self._build_playbooks_frame()
        self._build_settings_frame()
        self.show_frame("overview")

    def _build_right_rail(self):
        self.reports = ctk.CTkFrame(self, width=288, fg_color="#14191F")
        self.reports.grid(row=0, column=2, sticky="nsew", padx=(8, 12), pady=10)
        ctk.CTkLabel(self.reports, text="RUN CENTER", font=("Arial", 16, "bold"), text_color="#7AE582").pack(pady=16)
        self.run_state_label = ctk.CTkLabel(self.reports, text="State: Idle", text_color="#D7E3FC")
        self.run_state_label.pack()
        self.mode_badge = ctk.CTkLabel(self.reports, text=f"Backend: {self._current_mode_label()}", text_color="#F4D35E")
        self.mode_badge.pack(pady=(4, 10))

        self.stat_frames = {}
        for stat_name in ["Success", "Failed", "Duplicates"]:
            frame = ctk.CTkFrame(self.reports, fg_color="#222A33", height=70)
            frame.pack(fill="x", padx=14, pady=6)
            ctk.CTkLabel(frame, text=stat_name, font=("Arial", 12)).pack(pady=(5, 0))
            value = ctk.CTkLabel(frame, text="0", font=("Arial", 24, "bold"), text_color="#5ADBB5")
            value.pack(pady=(0, 5))
            self.stat_frames[stat_name] = value

        self.eta_label = ctk.CTkLabel(self.reports, text="ETA: --:--:--", text_color="gray")
        self.eta_label.pack(pady=10)

        ctk.CTkLabel(self.reports, text="Recent Events", font=("Arial", 13, "bold"), text_color="#D7E3FC").pack(pady=(10, 6))
        self.events_box = ctk.CTkTextbox(self.reports, height=150, fg_color="#0F1318", border_width=1)
        self.events_box.pack(fill="x", padx=14)
        self.events_box.configure(state="disabled")

        ctk.CTkLabel(self.reports, text="Health Notes", font=("Arial", 13, "bold"), text_color="#D7E3FC").pack(pady=(12, 6))
        self.health_box = ctk.CTkTextbox(self.reports, height=150, fg_color="#0F1318", border_width=1)
        self.health_box.pack(fill="x", padx=14)
        self.health_box.configure(state="disabled")

    def _build_overview_frame(self):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.frames["overview"] = frame
        ctk.CTkLabel(frame, text="OVERVIEW", font=("Arial", 24, "bold")).pack(pady=(14, 8))
        ctk.CTkLabel(
            frame,
            text="Quick business control panel for local/free outreach. Validate audience, apply a playbook, then run a controlled test.",
            text_color="#A7BBC7",
        ).pack(pady=(0, 18))

        actions = ctk.CTkFrame(frame, fg_color="transparent")
        actions.pack(fill="x", padx=16)
        ctk.CTkButton(actions, text="Load Contacts", command=self.load_file, fg_color="#2D9CDB").pack(side="left", padx=5)
        ctk.CTkButton(actions, text="Preflight Validate", command=self.preflight_validate, fg_color="#8E7DBE").pack(side="left", padx=5)
        ctk.CTkButton(actions, text="Apply Free Promo Setup", command=self._apply_free_promo_setup, fg_color="#41B3A2").pack(side="left", padx=5)
        ctk.CTkButton(actions, text="Next Best Action", command=self.next_best_action, fg_color="#27AE60").pack(side="left", padx=5)

        self.overview_box = ctk.CTkTextbox(frame, height=380, fg_color="#121820", border_width=1)
        self.overview_box.pack(fill="both", expand=True, padx=16, pady=16)
        self.overview_box.configure(state="disabled")

    def _build_campaign_frame(self):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.frames["campaign"] = frame
        top_shell = ctk.CTkFrame(frame, fg_color="transparent")
        top_shell.pack(fill="x", padx=12, pady=(0, 10))

        file_bar = ctk.CTkFrame(top_shell, fg_color="#16202A")
        file_bar.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(file_bar, text="LOAD CONTACTS", command=self.load_file, fg_color="#2D9CDB").pack(side="left", padx=8, pady=10)
        ctk.CTkButton(file_bar, text="VALIDATE", command=self.preflight_validate, fg_color="#8E7DBE").pack(side="left", padx=4, pady=10)
        ctk.CTkButton(file_bar, text="DUE TODAY", command=self.load_due_today, fg_color="#F39C12").pack(side="left", padx=4, pady=10)
        ctk.CTkButton(file_bar, text="RETRY FAILED", command=self.retry_failed, fg_color="#C97B63").pack(side="left", padx=4, pady=10)
        self.db_label = ctk.CTkLabel(file_bar, text="No database loaded", font=("Arial", 12))
        self.db_label.pack(side="right", padx=10)
        self.mode_label = ctk.CTkLabel(file_bar, text=f"Mode: {self._current_mode_label()}", font=("Arial", 11), text_color="#7AE582")
        self.mode_label.pack(side="right", padx=10)

        self.segment_banner = ctk.CTkLabel(top_shell, text="Active Audience: All Contacts", text_color="#F4D35E", font=("Arial", 12, "bold"))
        self.segment_banner.pack(anchor="w", pady=(0, 8))

        filters = ctk.CTkFrame(top_shell, fg_color="#141B22")
        filters.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(filters, text="Audience Slice", font=("Arial", 13, "bold")).grid(row=0, column=0, padx=10, pady=(10, 6), sticky="w")
        self.search_entry = ctk.CTkEntry(filters, placeholder_text="Search Name or Phone", width=210)
        self.search_entry.grid(row=0, column=1, padx=6, pady=(10, 6))
        self.search_entry.bind("<KeyRelease>", lambda _e: self.apply_filters())
        self.valid_only = ctk.CTkSwitch(filters, text="Valid Only", command=self.apply_filters)
        self.valid_only.grid(row=0, column=2, padx=6, pady=(10, 6))
        self.unsent_only = ctk.CTkSwitch(filters, text="Unsent Only", command=self.apply_filters)
        self.unsent_only.grid(row=0, column=3, padx=6, pady=(10, 6))
        self.media_only = ctk.CTkSwitch(filters, text="Has Media", command=self.apply_filters)
        self.media_only.grid(row=0, column=4, padx=6, pady=(10, 6))
        self.segment_col_menu = ctk.CTkOptionMenu(filters, values=["No Segment Column"], width=165, command=lambda _v: self._update_segment_values())
        self.segment_col_menu.grid(row=1, column=1, padx=6, pady=(0, 10), sticky="w")
        self.segment_value_menu = ctk.CTkOptionMenu(filters, values=["All"], width=125, command=lambda _v: self.apply_filters())
        self.segment_value_menu.grid(row=1, column=2, padx=6, pady=(0, 10), sticky="w")
        ctk.CTkButton(filters, text="Use Filtered", width=110, command=self.use_filtered_audience, fg_color="#27AE60").grid(row=1, column=3, padx=4, pady=(0, 10))
        ctk.CTkButton(filters, text="Reset", width=80, command=self.reset_filters, fg_color="#2C3E50").grid(row=1, column=4, padx=4, pady=(0, 10))
        ctk.CTkButton(filters, text="Preview Match", width=115, command=self.preview_first_match, fg_color="#2D9CDB").grid(row=1, column=5, padx=4, pady=(0, 10))

        segment_actions = ctk.CTkFrame(top_shell, fg_color="transparent")
        segment_actions.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(segment_actions, text="Save Segment", width=100, command=self.save_current_segment, fg_color="#8E7DBE").pack(side="left", padx=4)
        self.saved_segment_menu = ctk.CTkOptionMenu(segment_actions, values=self._segment_names(), width=150, command=lambda _v: None)
        self.saved_segment_menu.pack(side="left", padx=4)
        ctk.CTkButton(segment_actions, text="Load Segment", width=100, command=self.load_saved_segment, fg_color="#41B3A2").pack(side="left", padx=4)
        ctk.CTkButton(segment_actions, text="Export Filtered CSV", width=130, command=self.export_filtered_csv, fg_color="#F39C12").pack(side="left", padx=4)

        body = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        playbook_bar = ctk.CTkFrame(body, fg_color="transparent")
        playbook_bar.pack(fill="x", pady=(0, 8))
        self.template_menu = ctk.CTkOptionMenu(playbook_bar, values=list(self.templates.keys()), width=170, fg_color="#2B3A42")
        self.template_menu.set(next(iter(self.templates.keys())))
        self.template_menu.pack(side="left", padx=4)
        ctk.CTkButton(playbook_bar, text="Apply Template", width=120, command=lambda: self._apply_template(self.template_menu.get()), fg_color="#2D9CDB").pack(side="left", padx=4)
        self.template_name_entry = ctk.CTkEntry(playbook_bar, placeholder_text="Save current message as template", width=240)
        self.template_name_entry.pack(side="left", padx=4)
        ctk.CTkButton(playbook_bar, text="Save Template", width=110, command=self.save_current_template, fg_color="#27AE60").pack(side="left", padx=4)
        ctk.CTkButton(playbook_bar, text="Free Promo Setup", width=130, command=self._apply_free_promo_setup, fg_color="#41B3A2").pack(side="right", padx=4)

        placeholder_row = ctk.CTkFrame(body, fg_color="transparent")
        placeholder_row.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(placeholder_row, text="Placeholders:", text_color="#A7BBC7").pack(side="left", padx=(0, 8))
        for token in PLACEHOLDERS:
            ctk.CTkButton(
                placeholder_row,
                text=token,
                width=92,
                height=30,
                fg_color="#22303A",
                hover_color="#31424E",
                command=lambda value=token: self.insert_placeholder(value),
            ).pack(side="left", padx=3)

        composer = ctk.CTkFrame(body, fg_color="#141B22")
        composer.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(composer, text="Message Composer", font=("Arial", 14, "bold")).pack(anchor="w", padx=12, pady=(12, 6))
        self.msg_box = ctk.CTkTextbox(composer, height=180, fg_color="#0F1318", border_width=1)
        self.msg_box.pack(fill="x", padx=12, pady=(0, 8))
        self.msg_box.insert("1.0", self.templates.get("Festival Offer", "Hello {Name}!"))
        self.msg_box.bind("<KeyRelease>", lambda _e: self.refresh_preview())

        preview_head = ctk.CTkFrame(composer, fg_color="transparent")
        preview_head.pack(fill="x", padx=12, pady=(0, 6))
        ctk.CTkLabel(preview_head, text="Preview", font=("Arial", 13, "bold")).pack(side="left")
        self.img_label = ctk.CTkLabel(preview_head, text="No Media Attached", text_color="gray")
        self.img_label.pack(side="right")
        ctk.CTkButton(preview_head, text="Attach Media", width=120, command=self.attach_image, fg_color="#2C3E50").pack(side="right", padx=6)
        ctk.CTkButton(preview_head, text="Clear Media", width=100, command=self.clear_media, fg_color="#C97B63").pack(side="right", padx=6)

        self.preview_box = ctk.CTkTextbox(composer, height=140, fg_color="#0B1014", border_width=1)
        self.preview_box.pack(fill="x", padx=12, pady=(0, 10))
        self.preview_box.configure(state="disabled")

        action_bar = ctk.CTkFrame(composer, fg_color="transparent")
        action_bar.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkButton(action_bar, text="Schedule +1 Day", width=120, command=lambda: self.schedule_followup(1), fg_color="#8E7DBE").pack(side="left", padx=4)
        ctk.CTkButton(action_bar, text="Schedule +3 Days", width=120, command=lambda: self.schedule_followup(3), fg_color="#8E7DBE").pack(side="left", padx=4)
        self.tag_entry = ctk.CTkEntry(action_bar, placeholder_text="Tag filtered audience", width=180)
        self.tag_entry.pack(side="left", padx=4)
        ctk.CTkButton(action_bar, text="Tag Selected", width=110, command=self.tag_filtered, fg_color="#2D9CDB").pack(side="left", padx=4)
        ctk.CTkButton(action_bar, text="Mark No Reply", width=120, command=lambda: self.mark_outcome("No Reply"), fg_color="#F39C12").pack(side="right", padx=4)
        ctk.CTkButton(action_bar, text="Mark Interested", width=120, command=lambda: self.mark_outcome("Interested"), fg_color="#27AE60").pack(side="right", padx=4)

        sticky_run = ctk.CTkFrame(frame, fg_color="#141B22")
        sticky_run.pack(fill="x", padx=12, pady=(0, 6))
        self.start_btn = ctk.CTkButton(sticky_run, text="START ENGINE", fg_color="#27AE60", font=("Arial", 14, "bold"), height=46, command=self.start_campaign)
        self.start_btn.pack(side="left", expand=True, padx=5, pady=10)
        self.pause_btn = ctk.CTkButton(sticky_run, text="PAUSE", state="disabled", height=46, command=self.toggle_pause)
        self.pause_btn.pack(side="left", expand=True, padx=5, pady=10)
        self.stop_btn = ctk.CTkButton(sticky_run, text="STOP", fg_color="#C0392B", state="disabled", height=46, command=self.stop_campaign)
        self.stop_btn.pack(side="left", expand=True, padx=5, pady=10)

    def _build_audience_frame(self):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.frames["audience"] = frame
        ctk.CTkLabel(frame, text="AUDIENCE QA", font=("Arial", 24, "bold")).pack(pady=(14, 8))
        tools = ctk.CTkFrame(frame, fg_color="transparent")
        tools.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkButton(tools, text="Preflight Validate", command=self.preflight_validate, fg_color="#8E7DBE").pack(side="left", padx=4)
        ctk.CTkButton(tools, text="Load Due Today", command=self.load_due_today, fg_color="#F39C12").pack(side="left", padx=4)
        ctk.CTkButton(tools, text="Retry Failed", command=self.retry_failed, fg_color="#C97B63").pack(side="left", padx=4)
        ctk.CTkButton(tools, text="Export Filtered CSV", command=self.export_filtered_csv, fg_color="#2D9CDB").pack(side="left", padx=4)
        ctk.CTkButton(tools, text="Next Best Action", command=self.next_best_action, fg_color="#27AE60").pack(side="right", padx=4)
        self.audience_box = ctk.CTkTextbox(frame, height=620, fg_color="#121820", border_width=1)
        self.audience_box.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.audience_box.configure(state="disabled")

    def _build_playbooks_frame(self):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.frames["playbooks"] = frame
        ctk.CTkLabel(frame, text="PROMOTION PLAYBOOKS", font=("Arial", 24, "bold")).pack(pady=(14, 8))
        ctk.CTkLabel(
            frame,
            text="Local-first business use cases. Apply one, preview it, then run a safe controlled test.",
            text_color="#A7BBC7",
        ).pack(pady=(0, 14))
        board = ctk.CTkFrame(frame, fg_color="transparent")
        board.pack(fill="both", expand=True, padx=12, pady=8)
        board.grid_columnconfigure((0, 1), weight=1)
        for idx, (name, desc) in enumerate(PLAYBOOK_COPY.items()):
            card = ctk.CTkFrame(board, fg_color="#151D25", corner_radius=14)
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=8, pady=8)
            ctk.CTkLabel(card, text=name, font=("Arial", 16, "bold"), text_color="#7FB3FF").pack(anchor="w", padx=16, pady=(14, 8))
            ctk.CTkLabel(card, text=desc, wraplength=420, justify="left", text_color="#C6D3DD").pack(anchor="w", padx=16)
            ctk.CTkButton(card, text=f"Use {name}", command=lambda template_name=name: self._apply_template(template_name), fg_color="#27AE60").pack(anchor="w", padx=16, pady=16)

    def _build_settings_frame(self):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.frames["settings"] = frame
        ctk.CTkLabel(frame, text="EXECUTIVE SETTINGS", font=("Arial", 22, "bold")).pack(pady=24)
        settings_frame = ctk.CTkFrame(frame, fg_color="#141B22", width=660)
        settings_frame.pack(pady=10, padx=50, fill="x")

        ctk.CTkLabel(settings_frame, text="Wait Intervals (Seconds):").pack(pady=10)
        self.w_min = ctk.CTkEntry(settings_frame, placeholder_text="Min wait")
        self.w_min.insert(0, str(self.config.get("wait_min", 30)))
        self.w_min.pack(pady=5)
        self.w_max = ctk.CTkEntry(settings_frame, placeholder_text="Max wait")
        self.w_max.insert(0, str(self.config.get("wait_max", 55)))
        self.w_max.pack(pady=5)

        ctk.CTkLabel(settings_frame, text="Media Buffer Delay:").pack(pady=10)
        self.m_delay = ctk.CTkSlider(settings_frame, from_=1, to=15)
        self.m_delay.set(self.config.get("image_delay", 8))
        self.m_delay.pack(pady=5, padx=20)

        ctk.CTkLabel(settings_frame, text="Sender Backend:").pack(pady=10)
        current_mode = self.config.get("browser", "system")
        self.backend_menu = ctk.CTkOptionMenu(settings_frame, values=list(BROWSER_LABELS.values()), fg_color="#2B3A42")
        self.backend_menu.set(BROWSER_LABELS.get(current_mode, BROWSER_LABELS["system"]))
        self.backend_menu.pack(pady=5)

        ctk.CTkButton(frame, text="SAVE ALL CONFIGS", command=self.apply_settings, fg_color="#2980B9").pack(pady=36)

    def _current_mode_label(self):
        mode = self.config.get("browser", "system")
        return BROWSER_LABELS.get(mode, BROWSER_LABELS["system"])

    def _segment_names(self):
        return list(self.segments.keys()) if self.segments else ["No Saved Segments"]

    def _build_sender(self):
        mode = self.config.get("browser", "system")
        if mode == "desktop":
            return DesktopSender(speed=int(self.config.get("speed", 5)))
        return WebSender(browser_mode=mode)

    def _history_set(self):
        history_path = os.path.join(os.getcwd(), "sent_history.log")
        if not os.path.exists(history_path):
            return set()
        with open(history_path, "r") as handle:
            return {line.strip() for line in handle if line.strip()}

    def _set_health_notes(self, lines):
        self.health_box.configure(state="normal")
        self.health_box.delete("1.0", "end")
        self.health_box.insert("1.0", "\n".join(lines))
        self.health_box.configure(state="disabled")

    def _add_event(self, message):
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        self.events.append(line)
        self.events = self.events[-15:]
        if hasattr(self, "events_box"):
            self.events_box.configure(state="normal")
            self.events_box.delete("1.0", "end")
            self.events_box.insert("1.0", "\n".join(self.events))
            self.events_box.configure(state="disabled")

    def update_quote(self):
        if hasattr(self, "quote_label"):
            self.quote_label.configure(text=random.choice(self.quotes))
            self.after(8000, self.update_quote)

    def show_frame(self, name):
        for frame in self.frames.values():
            frame.grid_forget()
        self.frames[name].grid(row=0, column=0, sticky="nsew")

    def _ensure_contact_columns(self, df):
        ensured = df.copy()
        defaults = {
            "Phone_Number": "",
            "Name": "",
            "Image_Path": "",
            "Status": "Pending",
            "Timestamp": "",
            "Tag": "",
            "Reply_Outcome": "",
            "Follow_Up_Date": "",
            "Last_Sent_At": "",
            "Last_Template": "",
            "Attempt_Count": "0",
        }
        for key, value in defaults.items():
            if key not in ensured.columns:
                ensured[key] = value
        return ensured.fillna("")

    def _save_contact_file(self):
        if self.loaded_path is None or self.master_df is None:
            return
        if self.loaded_path.lower().endswith(".csv"):
            self.master_df.to_csv(self.loaded_path, index=False)
        else:
            self.master_df.to_excel(self.loaded_path, index=False)

    def _segment_columns(self):
        if self.master_df is None:
            return ["No Segment Column"]
        candidates = [col for col in self.master_df.columns if col not in SYSTEM_COLUMNS]
        preferred = [col for col in ["Tag", "City", "Status", "Category", "Source"] if col in self.master_df.columns]
        ordered = preferred + [col for col in candidates if col not in preferred]
        return ordered if ordered else ["No Segment Column"]

    def _update_segment_widgets(self):
        columns = self._segment_columns()
        self.segment_col_menu.configure(values=columns)
        self.segment_col_menu.set(columns[0])
        self._update_segment_values()

    def _update_segment_values(self):
        if self.master_df is None:
            self.segment_value_menu.configure(values=["All"])
            self.segment_value_menu.set("All")
            return
        column = self.segment_col_menu.get()
        if column == "No Segment Column" or column not in self.master_df.columns:
            values = ["All"]
        else:
            distinct = sorted({str(value).strip() for value in self.master_df[column].fillna("").astype(str) if str(value).strip()})
            values = ["All"] + distinct
        self.segment_value_menu.configure(values=values)
        self.segment_value_menu.set(values[0])
        self.apply_filters()

    def _render_message_for_contact(self, contact):
        template = self.msg_box.get("1.0", "end-1c")
        rendered = template
        if not contact:
            return rendered
        for key, value in contact.items():
            rendered = rendered.replace(f"{{{key}}}", str(value or ""))
        rendered = rendered.replace("{Name}", str(contact.get("Name", "Client") or "Client"))
        rendered = rendered.replace("{Phone_Number}", str(contact.get("Phone_Number", "") or ""))
        return rendered

    def _first_contact(self):
        if self.active_df is None or self.active_df.empty:
            return {}
        return self.active_df.iloc[0].fillna("").to_dict()

    def refresh_preview(self):
        contact = self._first_contact()
        preview = self._render_message_for_contact(contact) if contact else self.msg_box.get("1.0", "end-1c")
        summary = f"Preview For: {contact.get('Name', 'Client')} | {contact.get('Phone_Number', '')}\n\n" if contact else "Preview For: sample contact\n\n"
        media_source = os.path.basename(self.image_path) if self.image_path else (contact.get("Image_Path", "") if contact else "")
        media_line = f"Media: {media_source or 'No media attached'}\n"
        if hasattr(self, "preview_box"):
            self.preview_box.configure(state="normal")
            self.preview_box.delete("1.0", "end")
            self.preview_box.insert("1.0", summary + media_line + "\n" + preview)
            self.preview_box.configure(state="disabled")

    def _refresh_overview(self):
        if not hasattr(self, "overview_box"):
            return
        total = len(self.master_df) if self.master_df is not None else 0
        filtered = len(self.active_df) if self.active_df is not None else 0
        text = [
            f"Loaded file: {os.path.basename(self.loaded_path) if self.loaded_path else 'None'}",
            f"Backend: {self._current_mode_label()}",
            f"Intensity: {self.int_menu.get()}",
            f"Wait window: {self.w_min.get()}s - {self.w_max.get()}s",
            f"Media delay: {int(self.m_delay.get())}s",
            f"Total contacts: {total}",
            f"Active audience: {filtered}",
            f"Current segment: {self.active_segment_name}",
            "",
            "Recommended flow:",
            "1. Load contacts",
            "2. Preflight validate",
            "3. Build a filtered audience",
            "4. Preview first match",
            "5. Run text-only test",
            "6. Then run full promo/media campaign",
        ]
        self.overview_box.configure(state="normal")
        self.overview_box.delete("1.0", "end")
        self.overview_box.insert("1.0", "\n".join(text))
        self.overview_box.configure(state="disabled")

    def _refresh_audience_box(self):
        if not hasattr(self, "audience_box"):
            return
        if self.master_df is None:
            text = "No audience loaded."
        else:
            df = self.active_df if self.active_df is not None else self.master_df
            invalid = df["Phone_Number"].astype(str).apply(lambda value: len("".join(filter(str.isdigit, value))) < 10).sum()
            blank_name = df["Name"].astype(str).str.strip().eq("").sum()
            missing_media = df["Image_Path"].astype(str).str.strip().eq("").sum()
            sample = df.head(10).to_string(index=False)
            text = (
                f"Loaded file: {os.path.basename(self.loaded_path) if self.loaded_path else 'None'}\n"
                f"Active segment: {self.active_segment_name}\n"
                f"Rows in active audience: {len(df)}\n"
                f"Invalid numbers: {invalid}\n"
                f"Blank names: {blank_name}\n"
                f"Missing media rows: {missing_media}\n"
                "\nFirst 10 rows:\n"
                f"{sample}"
            )
        self.audience_box.configure(state="normal")
        self.audience_box.delete("1.0", "end")
        self.audience_box.insert("1.0", text)
        self.audience_box.configure(state="disabled")

    def _refresh_metrics(self):
        total = len(self.master_df) if self.master_df is not None else 0
        filtered = len(self.active_df) if self.active_df is not None else 0
        self.segment_banner.configure(text=f"Active Audience: {self.active_segment_name} ({filtered}/{total})")
        self.mode_label.configure(text=f"Mode: {self._current_mode_label()}")
        self.mode_badge.configure(text=f"Backend: {self._current_mode_label()}")
        for key, value in self.stats.items():
            self.stat_frames[key].configure(text=str(value))

    def _refresh_all_views(self):
        self._refresh_metrics()
        self._refresh_overview()
        self._refresh_audience_box()
        self.refresh_preview()

    def _write_session_report(self, number, status, media_source, backend, note=""):
        file_exists = os.path.exists(SESSION_REPORT)
        with open(SESSION_REPORT, "a", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if not file_exists:
                writer.writerow(["timestamp", "phone", "status", "media_source", "backend", "note"])
            writer.writerow([datetime.datetime.now().isoformat(timespec="seconds"), number, status, media_source, backend, note])

    def apply_settings(self):
        wait_min = int(self.w_min.get())
        wait_max = int(self.w_max.get())
        if wait_min > wait_max:
            wait_min, wait_max = wait_max, wait_min
        self.config["wait_min"] = wait_min
        self.config["wait_max"] = wait_max
        self.config["image_delay"] = int(self.m_delay.get())
        self.config["browser"] = LABEL_TO_BROWSER[self.backend_menu.get()]
        self.config["intensity"] = self.int_menu.get()
        save_config(self.config)
        self._set_health_notes(
            [
                f"Backend saved: {self._current_mode_label()}",
                f"Wait window: {wait_min}s - {wait_max}s",
                f"Media delay: {self.config['image_delay']}s",
                "Use web mode first for verification and testing.",
            ]
        )
        self._add_event("Settings saved.")
        self._refresh_all_views()
        messagebox.showinfo("Ghost Apex", "Configs synchronized successfully.")

    def load_file(self):
        path = filedialog.askopenfilename(filetypes=[("Data", "*.xlsx *.csv")])
        if not path:
            return
        df = pd.read_csv(path, dtype=str) if path.endswith(".csv") else pd.read_excel(path, dtype=str)
        if "Phone_Number" not in df.columns:
            df.rename(columns={df.columns[0]: "Phone_Number"}, inplace=True)
        self.loaded_path = path
        self.master_df = self._ensure_contact_columns(df)
        self.active_df = self.master_df.copy()
        self.db_label.configure(text=f"Loaded: {os.path.basename(path)}")
        self._update_segment_widgets()
        self._add_event(f"Loaded audience file: {os.path.basename(path)}")
        self._set_health_notes(
            [
                f"Loaded rows: {len(self.master_df)}",
                "Run preflight validate before a live campaign.",
                "Preview first match after applying your segment.",
                "Free/local promotion works best with smaller filtered audiences.",
            ]
        )
        self._refresh_all_views()

    def preflight_validate(self):
        if self.master_df is None:
            return messagebox.showerror("Validation", "Please load contacts first.")
        issues = []
        df = self.master_df
        invalid = df["Phone_Number"].astype(str).apply(lambda value: len("".join(filter(str.isdigit, value))) < 10).sum()
        if invalid:
            issues.append(f"Invalid numbers: {invalid}")
        duplicate_rows = df["Phone_Number"].astype(str).duplicated().sum()
        if duplicate_rows:
            issues.append(f"Duplicate rows in file: {duplicate_rows}")
        if df["Name"].astype(str).str.strip().eq("").sum():
            issues.append("Some rows are missing Name.")
        missing_media = 0
        for value in df["Image_Path"].astype(str):
            if value.strip() and not os.path.exists(value.strip()):
                missing_media += 1
        if missing_media:
            issues.append(f"Missing image files: {missing_media}")
        try:
            wait_min = int(self.w_min.get())
            wait_max = int(self.w_max.get())
            if wait_min > wait_max:
                issues.append("Wait min is greater than wait max.")
        except ValueError:
            issues.append("Wait values are not numeric.")

        if issues:
            self._set_health_notes(["Preflight found issues:"] + issues)
            self._add_event("Preflight completed with warnings.")
            messagebox.showwarning("Preflight Validate", "\n".join(issues))
        else:
            self._set_health_notes(["Preflight passed.", "Audience looks usable for a controlled test."])
            self._add_event("Preflight passed.")
            messagebox.showinfo("Preflight Validate", "Audience looks good for a controlled test.")

    def _segment_value_mask(self, df):
        column = self.segment_col_menu.get()
        value = self.segment_value_menu.get()
        if column == "No Segment Column" or value == "All" or column not in df.columns:
            return pd.Series([True] * len(df), index=df.index)
        return df[column].astype(str).str.strip().eq(value)

    def apply_filters(self):
        if self.master_df is None:
            return
        df = self.master_df.copy()
        mask = pd.Series([True] * len(df), index=df.index)
        query = self.search_entry.get().strip().lower()
        if query:
            combined = df["Name"].astype(str).str.lower() + " " + df["Phone_Number"].astype(str).str.lower()
            mask &= combined.str.contains(query, regex=False)
        if self.valid_only.get():
            mask &= df["Phone_Number"].astype(str).apply(lambda value: len("".join(filter(str.isdigit, value))) >= 10)
        if self.unsent_only.get():
            sent = self._history_set()
            mask &= ~df["Phone_Number"].astype(str).str.strip().isin(sent)
        if self.media_only.get():
            mask &= df["Image_Path"].astype(str).str.strip().ne("")
        mask &= self._segment_value_mask(df)
        self.active_df = df.loc[mask].copy()
        self.active_segment_name = "Filtered Audience"
        self._add_event(f"Applied filters. Active rows: {len(self.active_df)}")
        self._refresh_all_views()

    def reset_filters(self):
        if self.master_df is None:
            return
        self.search_entry.delete(0, "end")
        self.valid_only.deselect()
        self.unsent_only.deselect()
        self.media_only.deselect()
        self.segment_col_menu.set(self._segment_columns()[0])
        self._update_segment_values()
        self.active_df = self.master_df.copy()
        self.active_segment_name = "All Contacts"
        self._add_event("Filters reset.")
        self._refresh_all_views()

    def use_filtered_audience(self):
        if self.active_df is None:
            return
        self._set_health_notes(
            [
                f"Using filtered audience: {len(self.active_df)} rows",
                "Preview first match before sending.",
                "Text-only test first is still recommended.",
            ]
        )
        self._add_event(f"Using filtered audience with {len(self.active_df)} contacts.")

    def preview_first_match(self):
        self.refresh_preview()
        self._add_event("Preview refreshed for first matching contact.")

    def save_current_segment(self):
        if self.master_df is None:
            return messagebox.showerror("Segment", "Load contacts first.")
        name = f"Segment {len(self.segments) + 1}"
        self.segments[name] = {
            "search": self.search_entry.get().strip(),
            "valid_only": bool(self.valid_only.get()),
            "unsent_only": bool(self.unsent_only.get()),
            "media_only": bool(self.media_only.get()),
            "segment_col": self.segment_col_menu.get(),
            "segment_value": self.segment_value_menu.get(),
        }
        save_segments(self.segments)
        self.saved_segment_menu.configure(values=self._segment_names())
        self.saved_segment_menu.set(name)
        self._add_event(f"Saved segment: {name}")
        messagebox.showinfo("Segment", f"Saved current filters as {name}")

    def load_saved_segment(self):
        name = self.saved_segment_menu.get()
        if name not in self.segments:
            return
        config = self.segments[name]
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, config.get("search", ""))
        self.valid_only.select() if config.get("valid_only") else self.valid_only.deselect()
        self.unsent_only.select() if config.get("unsent_only") else self.unsent_only.deselect()
        self.media_only.select() if config.get("media_only") else self.media_only.deselect()
        if config.get("segment_col") in self._segment_columns():
            self.segment_col_menu.set(config.get("segment_col"))
        self._update_segment_values()
        if config.get("segment_value") in self.segment_value_menu.cget("values"):
            self.segment_value_menu.set(config.get("segment_value"))
        self.active_segment_name = name
        self.apply_filters()
        self._add_event(f"Loaded saved segment: {name}")

    def export_filtered_csv(self):
        if self.active_df is None or self.active_df.empty:
            return messagebox.showerror("Export", "No filtered audience to export.")
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        self.active_df.to_csv(path, index=False)
        self._add_event(f"Exported filtered audience to {os.path.basename(path)}")
        messagebox.showinfo("Export", "Filtered audience exported successfully.")

    def attach_image(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp;*.bmp"), ("All Files", "*.*")])
        if path:
            self.image_path = path
            self.img_label.configure(text=f"Linked: {os.path.basename(path)}", text_color="#3498db")
            self._add_event(f"Attached campaign media: {os.path.basename(path)}")
            self.refresh_preview()

    def clear_media(self):
        self.image_path = None
        self.img_label.configure(text="No Media Attached", text_color="gray")
        self._add_event("Cleared campaign media.")
        self.refresh_preview()

    def insert_placeholder(self, token):
        self.msg_box.insert("insert", token)
        self.refresh_preview()

    def save_current_template(self):
        name = self.template_name_entry.get().strip()
        if not name:
            return messagebox.showerror("Template", "Template name required.")
        self.templates[name] = self.msg_box.get("1.0", "end-1c").strip()
        save_templates(self.templates)
        self.template_menu.configure(values=list(self.templates.keys()))
        self.template_menu.set(name)
        self._add_event(f"Saved template: {name}")
        messagebox.showinfo("Template", f"Saved template: {name}")

    def _apply_template(self, template_name):
        template = self.templates.get(template_name)
        if not template:
            return
        self.msg_box.delete("1.0", "end")
        self.msg_box.insert("1.0", template)
        self.template_menu.set(template_name)
        defaults = PLAYBOOK_SETTINGS.get(template_name)
        if defaults:
            self.w_min.delete(0, "end")
            self.w_min.insert(0, str(defaults["wait_min"]))
            self.w_max.delete(0, "end")
            self.w_max.insert(0, str(defaults["wait_max"]))
            self.m_delay.set(defaults["image_delay"])
        self._set_health_notes(
            [
                f"Active playbook: {template_name}",
                PLAYBOOK_COPY.get(template_name, "Template ready."),
                "Preview first match, then run a controlled text-only test.",
            ]
        )
        self._add_event(f"Applied playbook: {template_name}")
        self.refresh_preview()

    def _apply_free_promo_setup(self):
        self.int_menu.set("Safe")
        self.backend_menu.set(BROWSER_LABELS["ghost"])
        self.w_min.delete(0, "end")
        self.w_min.insert(0, "30")
        self.w_max.delete(0, "end")
        self.w_max.insert(0, "55")
        self.m_delay.set(8)
        self._apply_template("Festival Offer")
        self._add_event("Applied free promo setup.")

    def schedule_followup(self, days):
        if self.master_df is None or self.active_df is None or self.active_df.empty:
            return messagebox.showerror("Follow-Up", "No active audience loaded.")
        due = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
        for idx in self.active_df.index:
            self.master_df.at[idx, "Follow_Up_Date"] = due
        self._save_contact_file()
        self._add_event(f"Scheduled follow-up in {days} day(s) for {len(self.active_df)} contacts.")
        messagebox.showinfo("Follow-Up", f"Scheduled follow-up for {len(self.active_df)} contacts.")
        self._refresh_all_views()

    def load_due_today(self):
        if self.master_df is None:
            return
        today = datetime.date.today().isoformat()
        df = self.master_df.copy()
        mask = df["Follow_Up_Date"].astype(str).str.strip().ne("") & (df["Follow_Up_Date"].astype(str) <= today)
        mask &= df["Reply_Outcome"].astype(str).str.strip().eq("")
        self.active_df = df.loc[mask].copy()
        self.active_segment_name = "Due Today"
        self._add_event(f"Loaded due-today queue: {len(self.active_df)} contacts.")
        self._refresh_all_views()

    def retry_failed(self):
        if self.master_df is None:
            return
        df = self.master_df.copy()
        self.active_df = df.loc[df["Status"].astype(str).str.strip().eq("Failed")].copy()
        self.active_segment_name = "Retry Failed"
        self._add_event(f"Loaded failed queue: {len(self.active_df)} contacts.")
        self._refresh_all_views()

    def tag_filtered(self):
        tag = self.tag_entry.get().strip()
        if not tag:
            return messagebox.showerror("Tag", "Enter a tag first.")
        if self.master_df is None or self.active_df is None or self.active_df.empty:
            return messagebox.showerror("Tag", "No active audience selected.")
        for idx in self.active_df.index:
            self.master_df.at[idx, "Tag"] = tag
        self._save_contact_file()
        self._add_event(f"Tagged {len(self.active_df)} contacts as {tag}.")
        self._refresh_all_views()

    def mark_outcome(self, outcome):
        if self.master_df is None or self.active_df is None or self.active_df.empty:
            return messagebox.showerror("Outcome", "No active audience selected.")
        for idx in self.active_df.index:
            self.master_df.at[idx, "Reply_Outcome"] = outcome
        self._save_contact_file()
        self._add_event(f"Marked {len(self.active_df)} contacts as {outcome}.")
        self._refresh_all_views()

    def next_best_action(self):
        if self.master_df is None:
            return messagebox.showinfo("Next Best Action", "Load contacts first.")
        failed = self.master_df["Status"].astype(str).str.strip().eq("Failed").sum()
        due = (
            self.master_df["Follow_Up_Date"].astype(str).str.strip().ne("")
            & (self.master_df["Follow_Up_Date"].astype(str) <= datetime.date.today().isoformat())
            & self.master_df["Reply_Outcome"].astype(str).str.strip().eq("")
        ).sum()
        if due:
            self.load_due_today()
            msg = f"Next best action: process due follow-ups ({due})."
        elif failed:
            self.retry_failed()
            msg = f"Next best action: retry failed sends ({failed})."
        else:
            self.apply_filters()
            msg = "Next best action: build a filtered audience and run a controlled promo test."
        self._set_health_notes([msg])
        self._add_event(msg)
        messagebox.showinfo("Next Best Action", msg)

    def start_campaign(self):
        if self.master_df is None or self.active_df is None or self.active_df.empty:
            return messagebox.showerror("Error", "Load contacts and choose an audience first.")
        self.running = True
        self.paused.set()
        self.start_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal")
        self.stop_btn.configure(state="normal")
        self.run_state_label.configure(text="State: Running")
        threading.Thread(target=self.work, daemon=True).start()

    def toggle_pause(self):
        if self.paused.is_set():
            self.paused.clear()
            self.pause_btn.configure(text="RESUME")
            self.run_state_label.configure(text="State: Paused")
            self._add_event("Campaign paused.")
        else:
            self.paused.set()
            self.pause_btn.configure(text="PAUSE")
            self.run_state_label.configure(text="State: Running")
            self._add_event("Campaign resumed.")

    def stop_campaign(self):
        self.running = False
        self.paused.set()
        self.run_state_label.configure(text="State: Stopping")
        self._add_event("Stop requested.")

    def work(self):
        sender = None
        start_time = time.time()
        try:
            sender = self._build_sender()
            rows = list(self.active_df.iterrows())
            backend_label = self._current_mode_label()
            for offset, (idx, contact) in enumerate(rows, start=1):
                if not self.running:
                    break
                self.paused.wait()

                number = "".join(filter(str.isdigit, str(contact.get("Phone_Number", ""))))
                if not number:
                    self.stats["Failed"] += 1
                    continue

                if is_duplicate(number):
                    self.stats["Duplicates"] += 1
                    self.master_df.at[idx, "Status"] = "Duplicate"
                    self._write_session_report(number, "Duplicate", "", backend_label, "Already in sent_history.log")
                    continue

                row_media = str(contact.get("Image_Path", "") or "").strip()
                media_source = self.image_path or row_media or None
                message = self._render_message_for_contact(contact.to_dict())
                success = sender.send_message(number, message, media_source, media_delay=int(self.m_delay.get()))

                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                attempts = int(str(self.master_df.at[idx, "Attempt_Count"] or "0"))
                self.master_df.at[idx, "Attempt_Count"] = str(attempts + 1)
                self.master_df.at[idx, "Timestamp"] = timestamp
                self.master_df.at[idx, "Last_Sent_At"] = timestamp
                self.master_df.at[idx, "Last_Template"] = self.template_menu.get()

                if success:
                    self.stats["Success"] += 1
                    self.master_df.at[idx, "Status"] = "Sent"
                    log_sent(number)
                    self._write_session_report(number, "Sent", media_source or "", backend_label, self.template_menu.get())
                else:
                    self.stats["Failed"] += 1
                    self.master_df.at[idx, "Status"] = "Failed"
                    self._write_session_report(number, "Failed", media_source or "", backend_label, "Sender returned False")

                self._save_contact_file()
                self._refresh_metrics()

                elapsed = time.time() - start_time
                average = elapsed / offset if offset else 0
                remaining = (len(rows) - offset) * average
                self.eta_label.configure(text=f"ETA: {str(datetime.timedelta(seconds=int(remaining)))}")

                wait = random.uniform(int(self.w_min.get()), int(self.w_max.get()))
                time.sleep(wait)

            self._add_event("Campaign completed.")
            self.run_state_label.configure(text="State: Idle")
            self._refresh_all_views()
            messagebox.showinfo("Ghost Apex", "Campaign synchronized successfully.")
        except Exception as exc:
            self._add_event(f"Engine error: {exc}")
            self.run_state_label.configure(text="State: Error")
            messagebox.showerror("Engine Error", str(exc))
        finally:
            self.running = False
            self.after(0, lambda: self.start_btn.configure(state="normal"))
            self.after(0, lambda: self.pause_btn.configure(state="disabled", text="PAUSE"))
            self.after(0, lambda: self.stop_btn.configure(state="disabled"))
            if sender and hasattr(sender, "close"):
                sender.close()


if __name__ == "__main__":
    GhostApexV4().mainloop()
