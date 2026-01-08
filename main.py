import qrcode
import crcmod
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from PIL import Image, ImageTk, ImageDraw, ImageGrab
import csv
import requests #for http
from io import BytesIO
import base64
import threading 
import pyperclip
import win32clipboard


class QRCodeGenerator:
    def generate(self, data):
        raise NotImplementedError(
            "Subclasses must implement the generate method.")

#ppromptpay qr generator
class PromptPayQRGenerator(QRCodeGenerator):
    def __init__(self, promptpay_id, amount=None):
        self.promptpay_id = promptpay_id
        self.amount = amount
        self.payload = ""

    def validate_id(self):
        if not ((len(self.promptpay_id) == 13 and 
                 self.promptpay_id.isdigit()) or 
                (len(
                    self.promptpay_id) == 10 and 
                    self.promptpay_id.startswith('0') and 
                    self.promptpay_id.isdigit())):
            raise ValueError("Invalid PromptPay ID.")

    def calculate_crc16(self, payload):
        crc16 = crcmod.predefined.mkCrcFun('crc-ccitt-false')
        checksum = crc16(payload.encode('ascii'))
        return f'{checksum:04X}'

    def generate_payload(self):
        if len(self.promptpay_id) == 10 and self.promptpay_id.startswith('0'):
            self.promptpay_id = '66' + self.promptpay_id[1:]

        payload = (
            "000201"
            "010211"
            "29370016A000000677010111"
            f"011300{self.promptpay_id}"
            "5802TH"
            "5303764"
        )

        if self.amount is not None:
            payload += f"54{len(f'{self.amount:.2f}'):02}{self.amount:.2f}"

        payload += "6304"
        payload += self.calculate_crc16(payload)
        self.payload = payload

    def generate(self):
        self.validate_id()
        self.generate_payload()
        qr = qrcode.QRCode(box_size=10, border=4)
        qr.add_data(self.payload)
        qr.make(fit=True)
        return qr.make_image(fill_color="black", back_color="white").convert("RGB")


    def fetch_exchange_rates(self):
        try:
            response = requests.get("https://api.exchangerate-api.com/v4/latest/THB")
            response.raise_for_status()
            rates = response.json()["rates"]
            return {currency: 1 / rate for currency, rate in rates.items()}
        except Exception as e:
            messagebox.showerror("Error", f"Failed to fetch exchange rates: {e}")
            return {}
        
    def generate_promptpay_qr(self, promptpay_id, amount=None):
        if len(promptpay_id) == 10 and promptpay_id.startswith('0'):
            promptpay_id = '66' + promptpay_id[1:]

        payload = (
            "000201"
            "010211"
            "29370016A000000677010111"
            f"011300{promptpay_id}"
            "5802TH"
            "5303764"
        )

        if amount is not None:
            payload += f"54{len(f'{amount:.2f}'):02}{amount:.2f}"

        payload += "6304"
        checksum = self.calculate_crc16(payload)
        payload += checksum

        return payload

class BaseApp(PromptPayQRGenerator):
    def __init__(self, root):
        super().__init__("", None)
        self.root = root
        self.setup_gui()

    def setup_gui(self):
        raise NotImplementedError("Subclasses must implement setup_gui.")
    

# Main PromptPay QR Code GUI application
class PromptPayQRApp(BaseApp):
    def setup_gui(self):
        self.root.title("PromptPay QR Code Generator")
        self.root.geometry("600x800")
        self.root.configure(bg="#f0f0f0")
        self.exchange_rates = self.fetch_exchange_rates()
        self.create_menu()

        # Main frame
        self.frame = ttk.Frame(self.root, padding="10")
        self.frame.pack(expand=True, fill=tk.BOTH)

        ttk.Label(
            self.frame, 
            text="PromptPay QR Code Generator", 
            font=("Helvetica", 16, "bold")).pack(pady=(5, 15))

        # PromptPay ID Entry
        ttk.Label(self.frame, text="PromptPay ID:").pack(pady=5)
        self.promptpay_id_entry = ttk.Entry(
            self.frame, width=30, 
            font=("Helvetica", 10))
        self.promptpay_id_entry.pack(pady=5)

        # Amount Entry
        ttk.Label(self.frame, text="Amount (optional):").pack(pady=5)
        self.amount_entry = ttk.Entry(
            self.frame, 
            width=30, 
            font=("Helvetica", 10))
        self.amount_entry.pack(pady=5)

        # Currency Selection
        ttk.Label(self.frame, text="Currency:").pack(pady=5)
        self.currency_var = tk.StringVar(value="THB")
        self.currency_menu = ttk.Combobox(
            self.frame, 
            textvariable=self.currency_var, 
            state="readonly", 
            font=("Helvetica", 10))
        self.currency_menu["values"] = sorted(self.exchange_rates.keys())
        self.currency_menu.pack(pady=5)

        # Add Logo
        self.add_logo_var = tk.BooleanVar(value=False)
        self.add_logo_checkbox = ttk.Checkbutton(
            self.frame, 
            text="Add Logo to QR Code", 
            variable=self.add_logo_var)
        self.add_logo_checkbox.pack(pady=5)

        # Generate Button
        self.generate_button = ttk.Button(
            self.frame, 
            text="Generate QR Code", 
            command=self.generate_qr_code)
        self.generate_button.pack(pady=10)

        # QR Code Display
        self.qr_label = ttk.Label(self.frame)
        self.qr_label.pack(pady=10)

        # Save QR Code Button
        self.save_button = ttk.Button(
            self.frame, 
            text="Save QR Code", 
            command=self.save_qr_code, 
            state=tk.DISABLED)
        self.save_button.pack(pady=10)


        # Frame for Copy Buttons
        copy_frame = ttk.Frame(self.frame)
        copy_frame.pack(pady=10)

        # Copy Payload Button
        self.copy_button = ttk.Button(
            copy_frame, 
            text="Copy Payload", 
            command=self.copy_to_clipboard)
        self.copy_button.grid(row=0, column=0, padx=5)


        # Copy Image Button
        self.copy_image_button = ttk.Button(
            copy_frame, text="Copy QR Code Image", 
            command=self.copy_image_to_clipboard)
        self.copy_image_button.grid(row=0, column=1, padx=5)


        # Export History Button
        self.export_button = ttk.Button(
            self.frame, text="Export History to CSV", 
            command=self.export_to_csv)
        self.export_button.pack(pady=10)

        # View History Button
        self.view_history_button = ttk.Button(
            self.frame, text="View History", 
            command=self.view_history)
        self.view_history_button.pack(pady=10)

        # History
        self.qr_history = []
        pass


    def generate_qr_code(self):
        promptpay_id = self.promptpay_id_entry.get()
        amount_text = self.amount_entry.get().strip()
        currency = self.currency_var.get()


        try:

            generator = PromptPayQRGenerator(promptpay_id)#+++

            generator.validate_id()#+++


            # Parse amount
            amount = None
            if amount_text:
                amount = float(amount_text)
                if amount < 0:
                    raise ValueError("Amount cannot be negative.")

            if amount is not None and currency != "THB":
                exchange_rates = self.fetch_exchange_rates()
                if currency in exchange_rates:
                    amount_in_thb = amount * exchange_rates[currency]
                else:
                    raise ValueError(f"Exchange rate for {currency} not available.")
            else:
                amount_in_thb = amount

            # Generate QR Code
            payload = self.generate_promptpay_qr(promptpay_id, amount_in_thb)
            qr = qrcode.QRCode(box_size=10, border=4)
            qr.add_data(payload)
            qr.make(fit=True)
            qr_image = qr.make_image(
                fill_color="black", 
                back_color="white").convert("RGB")

            self.qr_history.append({
                "id": promptpay_id,
                "amount": amount,
                "currency": currency,
                "payload": payload
            })

            if self.add_logo_var.get():
                logo_path = filedialog.askopenfilename(
                    filetypes=[("Image files", "*.png;*.jpg;*.jpeg")])
                if logo_path:
                    logo = Image.open(logo_path).convert("RGBA")
                    logo = logo.resize((60, 60), Image.Resampling.LANCZOS)
                    mask = Image.new("L", logo.size, 0)
                    draw = ImageDraw.Draw(mask)
                    draw.ellipse((0, 0, logo.size[0], logo.size[1]), fill=255)
                    qr_width, qr_height = qr_image.size
                    logo_pos = (
                        (qr_width - logo.size[0]) // 2, 
                        (qr_height - logo.size[1]) // 2)
                    qr_image.paste(logo, logo_pos, mask=mask)


            # Display QR Code
            qr_image.thumbnail((200, 200))
            self.qr_photo = ImageTk.PhotoImage(qr_image)
            self.qr_label.config(image=self.qr_photo)
            self.save_button.config(state=tk.NORMAL)

        except ValueError as e:
            messagebox.showerror("Error", str(e))
        except Exception as e:
            messagebox.showerror("Error", f"An unexpected error occurred: {e}")

    def save_qr_code(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("All files", "*.*")],
        )
        if file_path:
            self.qr_photo._PhotoImage__photo.write(file_path)
            messagebox.showinfo("Success", "QR Code saved successfully.")


    def copy_image_to_clipboard(self):
        if not hasattr(self, "qr_photo"):
            messagebox.showerror("Error", "No QR code available to copy.")
            return

        # Convert photo
        pil_image = ImageTk.getimage(self.qr_photo)

        # Save an image 
        output = BytesIO()
        pil_image.convert("RGB").save(output, "BMP")
        data = output.getvalue()[14:]
        output.close()

        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
        win32clipboard.CloseClipboard()

        messagebox.showinfo("Success", "QR code image copied to clipboard.")


    def copy_to_clipboard(self):
        if self.qr_history:
            payload = self.qr_history[-1]["payload"]
            self.root.clipboard_clear()
            self.root.clipboard_append(payload)
            self.root.update()
            messagebox.showinfo("Success", "Payload copied to clipboard.")


    def export_to_csv(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv", 
            filetypes=[("CSV files", "*.csv")])
        if file_path:
            with open(file_path, "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(
                    file, 
                    fieldnames=["id", "amount", "currency", "payload"])
                writer.writeheader()
                writer.writerows(self.qr_history)
            messagebox.showinfo("Success", "History exported to CSV.")

    def view_history(self):
        if not self.qr_history:
            messagebox.showinfo("History", "No QR code history available.")
            return

        history_window = tk.Toplevel(self.root)
        history_window.title("QR Code History")
        history_window.geometry("600x400")

        tree = ttk.Treeview(
            history_window, 
            columns=("ID", "Amount", "Currency", "Payload"), 
            show="headings")
        tree.heading("ID", text="PromptPay ID")
        tree.heading("Amount", text="Amount")
        tree.heading("Currency", text="Currency")
        tree.heading("Payload", text="Payload")

        for record in self.qr_history:
            tree.insert("", tk.END, values=(
                record["id"], 
                record["amount"], 
                record["currency"], 
                record["payload"]))

        tree.pack(expand=True, fill=tk.BOTH)
    def create_menu(self):
        menu_bar = tk.Menu(self.root)
        file_menu = tk.Menu(menu_bar, tearoff=0)
        file_menu.add_command(label="Exit", command=self.root.quit)
        menu_bar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menu_bar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menu_bar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menu_bar)

    def show_about(self):
        messagebox.showinfo(
            "About", "PromptPay QR Code Generator\nVersion 1.0")


def main():
    root = tk.Tk()
    app = PromptPayQRApp(root)
    root.mainloop()

main()