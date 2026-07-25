import os
import sqlite3
import hashlib
import customtkinter as ctk
from PIL import Image
from tkinter import filedialog, messagebox

SESSION_FILE = "session.txt"
DB_FILE = "chat_users.db"

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            is_banned INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()

# Global tracking variables for the multi-window workspace (Up to 4 users)
logged_in_users = {"User 1": None, "User 2": None, "User 3": None, "User 4": None}

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# --- AUTO LOGIN SESSION MANAGER ---
def save_session(username):
    with open(SESSION_FILE, "w") as f:
        f.write(username)

def get_saved_session():
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r") as f:
            return f.read().strip()
    return None

def clear_session():
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)

# --- HELPER: CHECK IF USER IS BANNED ---
def is_user_banned(username):
    if not username:
        return False
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT is_banned FROM users WHERE username = ?", (username,))
    result = cursor.fetchone()
    conn.close()
    return result and result[0] == 1

# --- ADMIN PANEL WINDOW ---
class AdminPanel(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Admin Panel - User Control")
        self.geometry("400x450")
        self.lift()
        self.attributes("-topmost", True)

        ctk.CTkLabel(self, text="Admin Control Panel", font=("Arial", 16, "bold")).pack(pady=15)

        self.user_scroll = ctk.CTkScrollableFrame(self, width=340, height=280)
        self.user_scroll.pack(pady=5, padx=10, fill="both", expand=True)

        refresh_btn = ctk.CTkButton(self, text="Refresh User List", fg_color="darkblue", command=self.load_users)
        refresh_btn.pack(pady=10)

        self.load_users()

    def load_users(self):
        for widget in self.user_scroll.winfo_children():
            widget.destroy()

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT username, is_banned FROM users")
        users = cursor.fetchall()
        conn.close()

        for user, is_banned in users:
            row_frame = ctk.CTkFrame(self.user_scroll, fg_color="transparent")
            row_frame.pack(fill="x", pady=4)

            status_text = "[BANNED]" if is_banned else "[ACTIVE]"
            color = "red" if is_banned else "green"

            ctk.CTkLabel(row_frame, text=f"{user} {status_text}", text_color=color, font=("Arial", 12)).pack(side="left", padx=5)

            delete_btn = ctk.CTkButton(row_frame, text="Delete", width=60, fg_color="darkred", hover_color="red", 
                                       command=lambda u=user: self.delete_user(u))
            delete_btn.pack(side="right", padx=2)

            ban_label = "Unban" if is_banned else "Ban"
            ban_color = "orange" if is_banned else "darkorange"
            ban_btn = ctk.CTkButton(row_frame, text=ban_label, width=60, fg_color=ban_color, 
                                    command=lambda u=user, b=is_banned: self.toggle_ban(u, b))
            ban_btn.pack(side="right", padx=2)

    def delete_user(self, username):
        if messagebox.askyesno("Confirm", f"Permanently delete user '{username}'?"):
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM users WHERE username = ?", (username,))
            conn.commit()
            conn.close()
            self.load_users()

    def toggle_ban(self, username, current_status):
        new_status = 0 if current_status else 1
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_banned = ? WHERE username = ?", (new_status, username))
        conn.commit()
        conn.close()
        self.load_users()

# --- ACCOUNT SETTINGS WINDOW ---
class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, parent, target_user, on_update_callback, refresh_admin_visibility):
        super().__init__(parent)
        self.title(f"Settings: {target_user}")
        self.geometry("360x360")
        self.lift()
        self.attributes("-topmost", True)
        
        self.target_user = target_user
        self.on_update_callback = on_update_callback
        self.refresh_admin_visibility = refresh_admin_visibility
        
        ctk.CTkLabel(self, text="Account Configuration", font=("Arial", 16, "bold")).pack(pady=15)
        
        self.new_user_input = ctk.CTkEntry(self, width=220, placeholder_text="Modify Username")
        self.new_user_input.insert(0, target_user)
        self.new_user_input.pack(pady=8)
        
        self.new_pass_input = ctk.CTkEntry(self, width=220, placeholder_text="New Password (or blank)", show="*")
        self.new_pass_input.pack(pady=8)
        
        save_btn = ctk.CTkButton(self, text="Save Changes", fg_color="darkgreen", command=self.save_settings)
        save_btn.pack(pady=12)
        
        logout_btn = ctk.CTkButton(self, text="Log Out", fg_color="gray", command=self.logout)
        logout_btn.pack(pady=5)
        
        delete_btn = ctk.CTkButton(self, text="❌ Delete Account", fg_color="darkred", hover_color="red", command=self.delete_account)
        delete_btn.pack(pady=15)

    def save_settings(self):
        new_name = self.new_user_input.get().strip()
        new_pass = self.new_pass_input.get().strip()
        
        if not new_name:
            messagebox.showerror("Error", "Username field must not be empty.")
            return
            
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        try:
            if new_pass:
                hashed = hash_password(new_pass)
                cursor.execute("UPDATE users SET username = ?, password = ? WHERE username = ?", (new_name, hashed, self.target_user))
            else:
                cursor.execute("UPDATE users SET username = ? WHERE username = ?", (new_name, self.target_user))
            conn.commit()
            
            if get_saved_session() == self.target_user:
                save_session(new_name)
                
            messagebox.showinfo("Success", "Account metadata modified successfully!")
            self.on_update_callback(new_name)
            self.refresh_admin_visibility()
            self.destroy()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "That target username is already assigned.")
        finally:
            conn.close()

    def logout(self):
        if get_saved_session() == self.target_user:
            clear_session()
        messagebox.showinfo("Logged Out", "Session detached. Please reboot the client tool.")
        os._exit(0)

    def delete_account(self):
        confirm = messagebox.askyesno("Confirm Danger Zone", f"Are you absolutely sure you want to permanently delete account '{self.target_user}'?\nThis cannot be undone!")
        if confirm:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM users WHERE username = ?", (self.target_user,))
            conn.commit()
            conn.close()
            
            if get_saved_session() == self.target_user:
                clear_session()
                
            messagebox.showwarning("Account Destroyed", f"The database has deleted '{self.target_user}'. The app will now shut down.")
            os._exit(0)

# --- AUTHENTICATION WINDOW ---
class AuthWindow(ctk.CTk):
    def __init__(self, user_label, on_success_callback=None, optional=False):
        super().__init__()
        self.user_label = user_label
        self.on_success_callback = on_success_callback
        self.optional = optional
        
        title_suffix = " (Optional)" if optional else ""
        self.title(f"Authentication Portal ({user_label}){title_suffix}")
        self.geometry("400x380")
        
        self.heading = ctk.CTkLabel(self, text=f"Sign In / Register - {user_label}", font=("Arial", 16, "bold"))
        self.heading.pack(pady=15)
        
        if optional:
            ctk.CTkLabel(self, text="This node is optional. You can skip it.", text_color="orange", font=("Arial", 11)).pack(pady=2)

        self.username_input = ctk.CTkEntry(self, width=240, placeholder_text="Enter Username")
        self.username_input.pack(pady=10)
        
        self.password_input = ctk.CTkEntry(self, width=240, placeholder_text="Enter Password", show="*")
        self.password_input.pack(pady=10)
        
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=10)
        
        ctk.CTkButton(btn_frame, text="Register", width=110, fg_color="darkgreen", command=self.register_account).pack(side="left", padx=6)
        ctk.CTkButton(btn_frame, text="Login", width=110, command=self.login_user).pack(side="left", padx=6)

        if optional:
            skip_btn = ctk.CTkButton(self, text="Skip This User", width=230, fg_color="gray", command=self.skip_user)
            skip_btn.pack(pady=5)
        
        self.status_lbl = ctk.CTkLabel(self, text=f"Provide credentials for {user_label}", font=("Arial", 11, "italic"))
        self.status_lbl.pack(pady=5)

    def register_account(self):
        username = self.username_input.get().strip()
        password = self.password_input.get().strip()
        
        if not username or not password:
            messagebox.showerror("Validation Failure", "Input entries cannot be submitted blank.")
            return
            
        hashed = hash_password(password)
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("SELECT username FROM users WHERE username = ?", (username,))
            if cursor.fetchone():
                messagebox.showerror("Error", "That profile name already exists inside the register index.")
                conn.close()
                return
            cursor.execute("INSERT INTO users (username, password, is_banned) VALUES (?, ?, 0)", (username, hashed))
            conn.commit()
            conn.close()
            messagebox.showinfo("Success", "Account built! Proceed to use the Login system.")
        except Exception as e:
            messagebox.showerror("Error", f"Database error: {e}")

    def login_user(self):
        global logged_in_users
        username = self.username_input.get().strip()
        password = self.password_input.get().strip()
        
        hashed = hash_password(password)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT username, password, is_banned FROM users WHERE username = ? AND password = ?", (username, hashed))
        user_found = cursor.fetchone()
        conn.close()
        
        if user_found:
            if user_found[2] == 1:
                messagebox.showerror("Access Denied", "This account has been banned by an administrator.")
                return

            for key, val in logged_in_users.items():
                if key != self.user_label and val == username:
                    messagebox.showerror("Error Match", "All workspace nodes must use alternate account identities.")
                    return

            logged_in_users[self.user_label] = username
            if self.user_label == "User 1":
                save_session(username)

            messagebox.showinfo("Success", f"{self.user_label} authenticated successfully as {username}!")
            self.destroy()
            if self.on_success_callback:
                self.on_success_callback()
            finalize_flow()
        else:
            messagebox.showerror("Auth Failure", "Invalid configuration parameters or bad database verification.")

    def skip_user(self):
        logged_in_users[self.user_label] = None
        self.destroy()
        if self.on_success_callback:
            self.on_success_callback()
        finalize_flow()

def finalize_flow():
    if all(logged_in_users[k] is not False for k in logged_in_users):
        launch_chat_interface()

# --- WORKSPACE CHAT RUNTIME ENGINE (DYNAMIC WINDOWS FOR ACTIVE USERS ONLY) ---
def launch_chat_interface():
    active_users = [(k, v) for k, v in logged_in_users.items() if v is not None]

    if not active_users:
        return

    coords = ["440x500+50+50", "440x500+510+50", "440x500+50+580", "440x500+510+580"]

    windows = []
    window_keys = []

    first_key, first_name = active_users[0]
    app1 = ctk.CTk()
    app1.title(f"Chat System Node {first_key} [Logged: {first_name}]")
    app1.geometry(coords[0])
    windows.append(app1)
    window_keys.append(first_key)

    for idx, (key, name) in enumerate(active_users[1:], start=1):
        w = ctk.CTkToplevel(app1)
        w.title(f"Chat System Node {key} [Logged: {name}]")
        w.geometry(coords[idx])
        windows.append(w)
        window_keys.append(key)

    for w in windows[1:]:
        app1.after(100, w.lift)

    shared_images = []

    logs = []
    for w in windows:
        log_frame = ctk.CTkScrollableFrame(w, width=400, height=360)
        log_frame.pack(pady=10, padx=10, fill="both", expand=True)
        logs.append(log_frame)

    def update_title(key_name, new_name):
        logged_in_users[key_name] = new_name
        if key_name in window_keys:
            idx = window_keys.index(key_name)
            windows[idx].title(f"Chat System Node {key_name} [Logged: {new_name}]")

    def broadcast_message_or_image(text_only=None, img_path=None, sender_name=""):
        for log_win in logs:
            msg_frame = ctk.CTkFrame(log_win, fg_color="transparent")
            msg_frame.pack(fill="x", pady=4, anchor="w")

            if img_path:
                try:
                    pil_img = Image.open(img_path)
                    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(120, 120))
                    shared_images.append(ctk_img)

                    ctk.CTkLabel(msg_frame, text=f"{sender_name}: ", font=("Arial", 12, "bold")).pack(side="left", padx=5)
                    ctk.CTkLabel(msg_frame, image=ctk_img, text="").pack(side="left")
                except Exception as e:
                    print(f"Error rendering image: {e}")
            else:
                ctk.CTkLabel(msg_frame, text=f"{sender_name}: {text_only}", font=("Arial", 13)).pack(side="left", padx=5)

    def dispatch_media(sender):
        if is_user_banned(sender):
            messagebox.showerror("BAN", "Your account has been banned. You cannot send media.")
            return
        file_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png *.jpg *.jpeg")])
        if file_path:
            broadcast_message_or_image(img_path=file_path, sender_name=sender)

    for idx, key in enumerate(window_keys):
        w = windows[idx]
        
        control_frame = ctk.CTkFrame(w)
        control_frame.pack(fill="x", side="bottom", padx=10, pady=10)
        
        msg_input = ctk.CTkEntry(control_frame, width=140, placeholder_text="Type message...")
        msg_input.pack(side="left", padx=2)
        
        def make_send_handler(inp_widget, key_name):
            def handler():
                sender = logged_in_users[key_name]
                if is_user_banned(sender):
                    messagebox.showerror("Access Denied", "Your account has been banned.")
                    return
                msg = inp_widget.get().strip()
                if msg:
                    broadcast_message_or_image(text_only=msg, sender_name=sender)
                    inp_widget.delete(0, "end")
            return handler

        ctk.CTkButton(control_frame, text="Send", width=40, command=make_send_handler(msg_input, key)).pack(side="left", padx=2)
        ctk.CTkButton(control_frame, text="📷", width=35, fg_color="purple", command=lambda k=key: dispatch_media(logged_in_users[k])).pack(side="left", padx=2)
        
        # Only User 1 gets the Admin Panel button (🛡️)
        if key == "User 1":
            ctk.CTkButton(control_frame, text="🛡️", width=35, fg_color="crimson", command=lambda parent_win=w: AdminPanel(parent_win)).pack(side="left", padx=2)
        
        # Settings button for all active windows
        ctk.CTkButton(control_frame, text="⚙️", width=35, fg_color="gray", command=lambda kw=key, pw=w: SettingsWindow(pw, logged_in_users[kw], lambda nn, kw_val=kw: update_title(kw_val, nn), lambda: None)).pack(side="left", padx=2)

    app1.mainloop()

# --- LAUNCH SEQUENCE ---
if __name__ == "__main__":
    saved_profile = get_saved_session()
    
    logged_in_users["User 3"] = False
    logged_in_users["User 4"] = False

    def prompt_user_4():
        auth4 = AuthWindow("User 4", on_success_callback=lambda: None, optional=True)
        auth4.geometry("400x380+700+200")

    def prompt_user_3():
        auth3 = AuthWindow("User 3", on_success_callback=prompt_user_4, optional=True)
        auth3.geometry("400x380+450+200")

    def prompt_user_2(auto_user1=False):
        # User 2 is now mandatory (optional=False), meaning no skip button will appear.
        auth2 = AuthWindow("User 2", on_success_callback=prompt_user_3, optional=False)
        auth2.geometry("400x380+200+200")
        if auto_user1:
            auth2.mainloop()

    if saved_profile:
        logged_in_users["User 1"] = saved_profile
        prompt_user_2(auto_user1=True)
    else:
        auth1 = AuthWindow("User 1", on_success_callback=lambda: prompt_user_2(auto_user1=False))
        auth1.geometry("400x380+50+200")
        auth1.mainloop()
