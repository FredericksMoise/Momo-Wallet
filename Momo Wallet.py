"""
MoMo Wallet - Lab 3 (Python, Level 200)
Name: Fredericks Moise Naabah| Index No:2526400352

"""

import hashlib
import hmac
import json
import math
import random
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

DATA_FILE = Path(__file__).with_name("momo_data.json")
MERCHANT_FEE_RATE = 0.01          # merchants pay 1% on money going out
MAX_PIN_TRIES = 3
DEFAULT_PIN = "1234"
# Transaction kinds that ADD money to the wallet (older kinds kept so old save files still load)
CREDIT_KINDS = ("Received", "Bank to Wallet", "Deposit", "Cash In")
BANK_KINDS = ("bank_in", "bank_out")
# Ghana mobile networks and the number prefixes they were issued
NETWORKS = {"MTN MoMo": ("024", "025", "053", "054", "055", "059"),
            "Telecel Cash": ("020", "050"),
            "AT Money": ("026", "027", "056", "057")}

LIGHT_BLUE, DARK, BG = "#add8e6", "#1b1b1b", "#ffffff"
GREEN, RED = "#2e7d32", "#c62828"


# ---------------- Part 1: Custom exceptions ----------------

class InsufficientFundsError(Exception):
    """Raised when an account does not have enough money."""


class PinError(Exception):
    """Base class for PIN problems."""


class WrongPinError(PinError):
    """Raised when the PIN is wrong."""


class AccountLockedError(PinError):
    """Raised after too many wrong PINs."""


# ---------------- Part 2: Model classes ----------------

def new_ref():
    """A 10-digit transaction ID, like the ones in real MoMo SMS receipts."""
    return "".join(random.choices("0123456789", k=10))


def hash_pin(pin, salt):
    """Hash a PIN with the phone number as salt. (Real systems use a slow, secret-salted hash.)"""
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()


def network_of(number):
    """Which network a number belongs to, judged by its prefix (None if unknown)."""
    for network, prefixes in NETWORKS.items():
        if number.startswith(prefixes):
            return network
    return None


class Transaction:
    """One line in an account's history."""

    def __init__(self, kind, amount, fee, balance_after, note="", time=None, ref=None):
        self.kind = kind          # "Sent", "Received", "Bank to Wallet", "Wallet to Bank", ...
        self.amount = amount
        self.fee = fee
        self.balance_after = balance_after
        self.note = note
        self.time = time or datetime.now().strftime("%d %b %Y %H:%M")
        self.ref = ref or new_ref()

    @property
    def is_credit(self):
        return self.kind in CREDIT_KINDS

    def to_dict(self):
        return {"kind": self.kind, "amount": self.amount, "fee": self.fee,
                "balance_after": self.balance_after, "note": self.note,
                "time": self.time, "ref": self.ref}

    def __str__(self):
        return f"{self.time}  {self.kind:<8} GH₵{self.amount:>8.2f}  bal GH₵{self.balance_after:.2f}"


class PaymentRequest:
    """A merchant asking a customer to pay. Waits in the customer's Approvals."""

    def __init__(self, requester_phone, requester_name, amount, time=None, ref=None):
        self.requester_phone = requester_phone
        self.requester_name = requester_name
        self.amount = amount
        self.time = time or datetime.now().strftime("%d %b %Y %H:%M")
        self.ref = ref or new_ref()

    def to_dict(self):
        return {"requester_phone": self.requester_phone, "requester_name": self.requester_name,
                "amount": self.amount, "time": self.time, "ref": self.ref}


class Account:
    """A personal mobile money account. Balance, PIN, bank balance and history are private."""

    def __init__(self, name, phone, balance=0.0, pin=DEFAULT_PIN, pin_hash=None, bank_balance=0.0):
        self._name = name
        self._phone = phone
        self._balance = balance
        self._bank_balance = bank_balance     # simulated linked bank account
        self._history = []
        self._pending = []                    # payment requests waiting for approval
        self._pin_hash = pin_hash or hash_pin(pin, phone)
        self._failed_attempts = 0

    # ----- read-only views (account.balance = 5 raises AttributeError) -----

    @property
    def name(self):
        return self._name

    @property
    def phone(self):
        return self._phone

    @property
    def balance(self):
        return self._balance

    @property
    def bank_balance(self):
        return self._bank_balance

    @property
    def history(self):
        return tuple(self._history)         # a copy: outside code can't edit past transactions

    @property
    def pending(self):
        return tuple(self._pending)

    def restore_history(self, transactions):
        """Used when loading from disk."""
        self._history = list(transactions)

    def restore_pending(self, requests):
        """Used when loading from disk."""
        self._pending = list(requests)

    # ----- things subclasses can change -----

    def fee_for(self, amount):
        """Personal accounts pay no fee."""
        return 0.0

    def account_type(self):
        return "Personal"

    def display_name(self):
        return self._name

    def can_request_payment(self):
        """Only merchants can ask customers to pay."""
        return False

    def can_choose_network(self):
        """Personal accounts pick the network when they send money."""
        return True

    # ----- security -----

    def check_pin(self, pin):
        if self._failed_attempts >= MAX_PIN_TRIES:
            raise AccountLockedError("This account is locked after too many wrong PINs. "
                                     "Restart the app to unlock it (demo only).")
        if not hmac.compare_digest(hash_pin(pin, self._phone), self._pin_hash):
            self._failed_attempts += 1
            left = MAX_PIN_TRIES - self._failed_attempts
            if left <= 0:
                raise AccountLockedError("Too many wrong PINs. This account is now locked. "
                                         "Restart the app to unlock it (demo only).")
            raise WrongPinError(f"Wrong PIN. {left} attempt(s) left.")
        self._failed_attempts = 0

    # ----- money -----

    def check_amount(self, amount):
        # isfinite rejects nan and inf, which would otherwise slip past "<= 0"
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Amount must be a positive number")

    def ensure_funds(self, amount):
        """Return amount + fee, or raise InsufficientFundsError."""
        total = round(amount + self.fee_for(amount), 2)
        if total > self._balance:
            raise InsufficientFundsError(
                f"You need GH₵{total:.2f} but your balance is GH₵{self._balance:.2f}")
        return total

    def ensure_bank_funds(self, amount):
        if amount > self._bank_balance:
            raise InsufficientFundsError(
                f"Your bank account only has GH₵{self._bank_balance:.2f}")

    def deposit(self, amount, kind="Deposit", note="", ref=None):
        self.check_amount(amount)
        self._balance = round(self._balance + amount, 2)
        tx = Transaction(kind, amount, 0.0, self._balance, note, ref=ref)
        self._history.append(tx)
        return tx

    def withdraw(self, amount, kind="Withdraw", note="", ref=None):
        self.check_amount(amount)
        fee = self.fee_for(amount)
        total = self.ensure_funds(amount)
        self._balance = round(self._balance - total, 2)
        tx = Transaction(kind, amount, fee, self._balance, note, ref=ref)
        self._history.append(tx)
        return tx

    def transfer_to(self, other, amount):
        if other is self:
            raise ValueError("You cannot send money to yourself")
        # Validate first, so the deposit below can never fail after the
        # withdrawal has already happened (no money lost halfway).
        self.check_amount(amount)
        ref = new_ref()                      # both sides share one transaction ID
        tx = self.withdraw(amount, "Sent", f"to {other.display_name()}", ref)
        other.deposit(amount, "Received", f"from {self.display_name()}", ref)
        return tx

    # ----- bank services -----

    def bank_to_wallet(self, amount):
        self.check_amount(amount)
        self.ensure_bank_funds(amount)
        self._bank_balance = round(self._bank_balance - amount, 2)
        return self.deposit(amount, "Bank to Wallet")

    def wallet_to_bank(self, amount):
        tx = self.withdraw(amount, "Wallet to Bank")      # checks amount and funds first
        self._bank_balance = round(self._bank_balance + amount, 2)
        return tx

    # ----- approvals -----

    def receive_request(self, request):
        self._pending.append(request)

    def find_request(self, ref):
        for request in self._pending:
            if request.ref == ref:
                return request
        raise ValueError("That request is no longer pending")

    def pay_request(self, request, requester):
        """Approve a payment request: pay the requester, then remove it from Approvals."""
        if request not in self._pending:
            raise ValueError("That request is no longer pending")
        tx = self.transfer_to(requester, request.amount)  # raises before removal if it fails
        self._pending.remove(request)
        return tx

    def reject_request(self, request):
        if request not in self._pending:
            raise ValueError("That request is no longer pending")
        self._pending.remove(request)

    # ----- saving -----

    def to_dict(self):
        return {"type": "personal", "name": self._name, "phone": self._phone,
                "balance": self._balance, "bank_balance": self._bank_balance,
                "pin_hash": self._pin_hash,
                "history": [t.to_dict() for t in self._history],
                "pending": [r.to_dict() for r in self._pending]}

    def __str__(self):
        return f"{self._name} ({self._phone}) - GH₵{self._balance:.2f}"


class MerchantAccount(Account):
    """A business account: pays a fee on money going out, and can request payments."""

    def __init__(self, name, phone, business, balance=0.0, pin=DEFAULT_PIN,
                 pin_hash=None, bank_balance=0.0):
        super().__init__(name, phone, balance, pin, pin_hash, bank_balance)
        self._business = business

    @property
    def business(self):
        return self._business

    def fee_for(self, amount):
        return round(amount * MERCHANT_FEE_RATE, 2)

    def account_type(self):
        return "Merchant"

    def display_name(self):
        return self._business

    def can_request_payment(self):
        return True

    def can_choose_network(self):
        return False

    def request_payment(self, customer, amount):
        """Ask a customer to pay. No money moves until they approve."""
        if customer is self:
            raise ValueError("You cannot request money from yourself")
        self.check_amount(amount)
        request = PaymentRequest(self.phone, self.display_name(), amount)
        customer.receive_request(request)
        return request

    def to_dict(self):
        data = super().to_dict()
        data["type"] = "merchant"
        data["business"] = self._business
        return data

    def __str__(self):
        return f"{self._business} [Merchant] ({self._phone}) - GH₵{self._balance:.2f}"


# ---------------- Part 3: Saving and loading ----------------

def account_from_dict(data):
    """Build the right kind of account from saved data."""
    pin_hash = data.get("pin_hash")          # older save files have none: default PIN is used
    bank = data.get("bank_balance", 0.0)     # older save files have no bank balance
    if data["type"] == "merchant":
        account = MerchantAccount(data["name"], data["phone"], data["business"],
                                  data["balance"], pin_hash=pin_hash, bank_balance=bank)
    else:
        account = Account(data["name"], data["phone"], data["balance"],
                          pin_hash=pin_hash, bank_balance=bank)
    account.restore_history([Transaction(**t) for t in data["history"]])
    account.restore_pending([PaymentRequest(**r) for r in data.get("pending", [])])
    return account


def demo_accounts():
    crooks = Account("Crooks Potter", "0553091918", 5000.0, pin="5614", bank_balance=2000.0)
    kofi = Account("Kofi Boateng", "0553334444", 200.0, pin="4321", bank_balance=500.0)
    shop = MerchantAccount("Fn_Potter", "0249753555", "Thygrace Enterprise", 10000.0,
                           pin="1014", bank_balance=5000.0)
    esi = Account("Esi Owusu", "0201234567", 300.0, pin="1111", bank_balance=100.0)   # Telecel
    yaw = Account("Yaw Mensah", "0271234567", 300.0, pin="2222", bank_balance=100.0)  # AT
    shop.request_payment(crooks, 150.0)      # a ready-made request to try in Approvals
    return [crooks, kofi, shop, esi, yaw]


def save_accounts(accounts):
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump([a.to_dict() for a in accounts.values()], file, indent=2)


def load_accounts():
    """Return a dictionary {phone: account}. Makes 3 demo accounts on the first run."""
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        accounts = [account_from_dict(d) for d in data]
        if not accounts:
            raise ValueError("no accounts in file")
    except FileNotFoundError:
        accounts = demo_accounts()
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        # Unreadable or damaged file: keep a copy instead of silently overwriting it.
        try:
            DATA_FILE.replace(DATA_FILE.with_suffix(".bak"))
        except OSError:
            pass
        accounts = demo_accounts()
    return {a.phone: a for a in accounts}


# ---------------- Part 4: The app (GUI) ----------------

class TransactionDialog(tk.Toplevel):
    """Pop-up for Send Money / Request Payment / Bank to Wallet / Wallet to Bank."""

    TITLES = {"send": "Send Money", "request": "Request Payment",
              "bank_in": "Bank to Wallet", "bank_out": "Wallet to Bank"}
    NUMBER_LABELS = {"send": "Recipient number", "request": "Customer number"}

    def __init__(self, app, kind):
        super().__init__(app.root)
        self.app, self.kind = app, kind
        self.title(self.TITLES[kind])
        self.configure(bg=BG, padx=28, pady=20)
        self.resizable(False, False)
        self.transient(app.root)

        tk.Label(self, text=self.TITLES[kind], font=("Segoe UI", 15, "bold"),
                 bg=BG, fg=DARK).grid(row=0, column=0, columnspan=2, pady=(0, 12))

        row = 1
        if kind in BANK_KINDS:
            tk.Label(self, text=f"Linked bank balance: GH₵{app.current.bank_balance:,.2f}",
                     bg=BG, fg="#555555").grid(row=row, column=0, columnspan=2, pady=(0, 8))
            row += 1
        self.network = None
        if kind == "send" and app.current.can_choose_network():
            tk.Label(self, text="Network", bg=BG).grid(row=row, column=0, sticky="e", pady=4)
            self.network = ttk.Combobox(self, values=list(NETWORKS), state="readonly", width=19)
            self.network.current(0)
            self.network.grid(row=row, column=1, padx=8)
            row += 1
        self.phone = None
        if kind in self.NUMBER_LABELS:
            tk.Label(self, text=self.NUMBER_LABELS[kind], bg=BG).grid(row=row, column=0, sticky="e", pady=4)
            self.phone = tk.Entry(self, width=22)
            self.phone.grid(row=row, column=1, padx=8)
            row += 1
        tk.Label(self, text="Amount (GH₵)", bg=BG).grid(row=row, column=0, sticky="e", pady=4)
        self.amount = tk.Entry(self, width=22)
        self.amount.grid(row=row, column=1, padx=8)
        row += 1
        tk.Label(self, text="Your PIN", bg=BG).grid(row=row, column=0, sticky="e", pady=4)
        self.pin = tk.Entry(self, width=22, show="•")
        self.pin.grid(row=row, column=1, padx=8)
        row += 1

        buttons = tk.Frame(self, bg=BG)
        buttons.grid(row=row, column=0, columnspan=2, pady=(14, 0))
        tk.Button(buttons, text="Confirm", width=10, bg=DARK, fg="white",
                  command=self.on_confirm).pack(side="left", padx=5)
        tk.Button(buttons, text="Cancel", width=10, command=self.destroy).pack(side="left", padx=5)

        self.bind("<Return>", lambda event: self.on_confirm())
        (self.phone or self.amount).focus_set()
        self.wait_visibility()
        self.grab_set()

    def on_confirm(self):
        phone_text = self.phone.get() if self.phone else ""
        network = self.network.get() if self.network else None
        done = self.app.handle(self.kind, self.amount.get(), phone_text, self.pin.get(),
                               self, network)
        if done:
            self.destroy()
        elif self.winfo_exists():
            self.pin.delete(0, "end")


class CashOutDialog(tk.Toplevel):
    """Allow Cashout / Done. Allowing shows a bold confirmation, and the Allow button
    turns into "Go to Approvals"."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Cash Out")
        self.configure(bg=BG, padx=40, pady=24)
        self.resizable(False, False)
        self.transient(app.root)

        self.heading = tk.Label(self, text="", font=("Segoe UI", 16, "bold"), bg=BG, fg=GREEN)
        self.heading.pack()
        self.message = tk.Label(self, text="Allow cashout on your wallet?",
                                bg=BG, fg=DARK, justify="center")
        self.message.pack(pady=(4, 16))

        buttons = tk.Frame(self, bg=BG)
        buttons.pack()
        self.allow_button = tk.Button(buttons, text="Allow Cashout", width=16, pady=6,
                                      bg=DARK, fg="white", command=self.on_allow)
        self.allow_button.pack(side="left", padx=5)
        tk.Button(buttons, text="Done", width=10, pady=6, command=self.destroy).pack(side="left", padx=5)
        self.wait_visibility()
        self.grab_set()

    def on_allow(self):
        self.heading.config(text="Cashout allowed")
        self.message.config(text="You have allowed cashout.\n"
                                 "You can go to Approvals to view pending transactions.")
        self.allow_button.config(text="Go to Approvals", command=self.go_to_approvals)

    def go_to_approvals(self):
        self.destroy()
        ApprovalsDialog(self.app)


class BankMenu(tk.Toplevel):
    """Small menu: choose Bank to Wallet or Wallet to Bank."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Bank Services")
        self.configure(bg=BG, padx=30, pady=20)
        self.resizable(False, False)
        self.transient(app.root)

        tk.Label(self, text="Bank Services", font=("Segoe UI", 15, "bold"),
                 bg=BG, fg=DARK).pack(pady=(0, 6))
        tk.Label(self, text=f"Linked bank balance: GH₵{app.current.bank_balance:,.2f}",
                 bg=BG, fg="#555555").pack(pady=(0, 14))
        tk.Button(self, text="Bank to Wallet", width=22, pady=6, bg=DARK, fg="white",
                  command=lambda: self.choose("bank_in")).pack(pady=4)
        tk.Button(self, text="Wallet to Bank", width=22, pady=6, bg=DARK, fg="white",
                  command=lambda: self.choose("bank_out")).pack(pady=4)
        tk.Button(self, text="Close", width=22, command=self.destroy).pack(pady=(10, 0))
        self.wait_visibility()
        self.grab_set()

    def choose(self, kind):
        self.destroy()
        TransactionDialog(self.app, kind)


class ApprovalsDialog(tk.Toplevel):
    """Pending payment requests. Approve (needs PIN) or reject."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Approvals")
        self.configure(bg=BG, padx=24, pady=18)
        self.resizable(False, False)
        self.transient(app.root)

        tk.Label(self, text="Approvals", font=("Segoe UI", 15, "bold"),
                 bg=BG, fg=DARK).pack(pady=(0, 4))
        self.empty_label = tk.Label(self, bg=BG, fg="#555555")
        self.empty_label.pack(pady=(0, 6))

        columns = ("from", "amount", "time")
        self.table = ttk.Treeview(self, columns=columns, show="headings",
                                  height=6, selectmode="browse")
        for col, width in zip(columns, (200, 90, 130)):
            self.table.heading(col, text=col.title())
            self.table.column(col, width=width, anchor="center")
        self.table.pack()

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(pady=(12, 0))
        tk.Button(buttons, text="Approve", width=10, bg=DARK, fg="white",
                  command=self.approve).pack(side="left", padx=5)
        tk.Button(buttons, text="Reject", width=10, command=self.reject).pack(side="left", padx=5)
        tk.Button(buttons, text="Close", width=10, command=self.destroy).pack(side="left", padx=5)

        self.reload()
        self.wait_visibility()
        self.grab_set()

    def reload(self):
        self.table.delete(*self.table.get_children())
        requests = self.app.current.pending
        for r in requests:
            self.table.insert("", "end", iid=r.ref,
                              values=(r.requester_name, f"GH₵{r.amount:.2f}", r.time))
        self.empty_label.config(
            text="" if requests else "No pending requests")

    def selected(self):
        chosen = self.table.selection()
        if not chosen:
            messagebox.showinfo("Approvals", "Select a request first.", parent=self)
            return None
        return chosen[0]

    def approve(self):
        ref = self.selected()
        if ref is None:
            return
        pin = simpledialog.askstring("Approve payment", "Enter your PIN to approve:",
                                     show="•", parent=self)
        if pin is None:
            return
        self.app.approve(ref, pin, self)
        if self.winfo_exists():              # a locked account closes everything
            self.reload()

    def reject(self):
        ref = self.selected()
        if ref is None:
            return
        if not messagebox.askyesno("Reject", "Reject this payment request?", parent=self):
            return
        self.app.reject(ref, self)
        if self.winfo_exists():
            self.reload()


class SwitchAccountDialog(tk.Toplevel):
    """Pick any account and jump straight to it, without logging in again."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Switch Account")
        self.configure(bg=BG, padx=24, pady=18)
        self.resizable(False, False)
        self.transient(app.root)

        tk.Label(self, text="Switch Account", font=("Segoe UI", 15, "bold"),
                 bg=BG, fg=DARK).pack(pady=(0, 4))
        tk.Label(self, text="Choose an account to switch to.",
                 bg=BG, fg="#555555").pack(pady=(0, 8))

        columns = ("name", "phone", "type")
        self.table = ttk.Treeview(self, columns=columns, show="headings",
                                  height=6, selectmode="browse")
        for col, width in zip(columns, (200, 110, 90)):
            self.table.heading(col, text=col.title())
            self.table.column(col, width=width, anchor="center")
        for account in app.accounts.values():
            name = account.display_name()
            if account is app.current:
                name += " (current)"
            self.table.insert("", "end", iid=account.phone,
                              values=(name, account.phone, account.account_type()))
        self.table.selection_set(app.current.phone)
        self.table.pack()
        self.table.bind("<Double-1>", lambda event: self.on_switch())

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(pady=(12, 0))
        tk.Button(buttons, text="Switch", width=10, bg=DARK, fg="white",
                  command=self.on_switch).pack(side="left", padx=5)
        tk.Button(buttons, text="Cancel", width=10, command=self.destroy).pack(side="left", padx=5)
        self.wait_visibility()
        self.grab_set()

    def on_switch(self):
        chosen = self.table.selection()
        if not chosen:
            messagebox.showinfo("Switch Account", "Select an account first.", parent=self)
            return
        phone = chosen[0]
        self.destroy()
        self.app.switch_to(phone)


class MoMoApp:
    """The window. Everything the GUI needs lives on self, so no global."""

    def __init__(self, root):
        self.root = root
        self.accounts = load_accounts()
        self.current = None
        self.show_balance = False

        root.title("MoMo Wallet")
        root.configure(bg=BG)
        root.geometry("660x620")
        root.resizable(False, False)
        self.show_login()

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    # ----- login screen -----

    def show_login(self):
        self.clear()
        self.current = None
        self.show_balance = False

        header = tk.Frame(self.root, bg=LIGHT_BLUE)
        header.pack(fill="x")
        tk.Label(header, text="MoMo", font=("Segoe UI", 34, "bold"),
                 bg=LIGHT_BLUE, fg=DARK).pack(pady=(30, 0))
        tk.Label(header, text="Mobile Money Wallet", bg=LIGHT_BLUE, fg=DARK).pack(pady=(0, 30))

        form = tk.Frame(self.root, bg=BG)
        form.pack(pady=30)
        tk.Label(form, text="Mobile number", bg=BG, anchor="w").pack(fill="x")
        self.login_phone = tk.Entry(form, width=28, font=("Segoe UI", 12))
        self.login_phone.pack(pady=(2, 12))
        tk.Label(form, text="PIN", bg=BG, anchor="w").pack(fill="x")
        self.login_pin = tk.Entry(form, width=28, font=("Segoe UI", 12), show="•")
        self.login_pin.pack(pady=(2, 18))
        tk.Button(form, text="Log in", width=26, pady=6, bg=DARK, fg="white",
                  command=self.on_login).pack()
        self.login_pin.bind("<Return>", lambda event: self.on_login())
        self.login_phone.bind("<Return>", lambda event: self.login_pin.focus_set())
        self.login_phone.focus_set()

    def on_login(self):
        phone = self.login_phone.get().strip().replace(" ", "")
        account = self.accounts.get(phone)
        try:
            if account is None:
                raise WrongPinError("Wrong mobile number or PIN.")
            account.check_pin(self.login_pin.get())
        except PinError as error:
            messagebox.showerror("Login failed", str(error))
            self.login_pin.delete(0, "end")
            return
        self.current = account
        self.show_dashboard()

    # ----- dashboard -----

    def show_dashboard(self):
        self.clear()
        account = self.current

        header = tk.Frame(self.root, bg=LIGHT_BLUE, padx=22, pady=14)
        header.pack(fill="x")
        top = tk.Frame(header, bg=LIGHT_BLUE)
        top.pack(fill="x")
        tk.Label(top, text=f"Hello, {account.name.split()[0]}", font=("Segoe UI", 16, "bold"),
                 bg=LIGHT_BLUE, fg=DARK).pack(side="left")
        tk.Button(top, text="Log out", relief="flat", bg=LIGHT_BLUE, fg=DARK,
                  command=self.show_login).pack(side="right")
        tk.Button(top, text="Switch Account", relief="flat", bg=LIGHT_BLUE, fg=DARK,
                  command=lambda: SwitchAccountDialog(self)).pack(side="right", padx=(0, 6))
        self.info_label = tk.Label(header, bg=LIGHT_BLUE, fg=DARK, anchor="w")
        self.info_label.pack(fill="x", pady=(2, 8))
        tk.Label(header, text="Available balance", bg=LIGHT_BLUE, fg=DARK, anchor="w").pack(fill="x")
        row = tk.Frame(header, bg=LIGHT_BLUE)
        row.pack(fill="x")
        self.balance_label = tk.Label(row, font=("Segoe UI", 28, "bold"), bg=LIGHT_BLUE, fg=DARK)
        self.balance_label.pack(side="left")
        self.toggle_button = tk.Button(row, width=6, command=self.toggle_balance)
        self.toggle_button.pack(side="left", padx=14)

        actions = tk.Frame(self.root, bg=BG)
        actions.pack(pady=16)
        buttons = [("Send Money", lambda: TransactionDialog(self, "send")),
                   ("Cash Out", self.on_cash_out),
                   ("Approvals", lambda: ApprovalsDialog(self)),
                   ("Bank Services", lambda: BankMenu(self))]
        if account.can_request_payment():            # merchants only
            buttons.insert(2, ("Request Payment", lambda: TransactionDialog(self, "request")))
        for text, command in buttons:
            button = tk.Button(actions, text=text, width=12, pady=8, bg=DARK, fg="white",
                               command=command)
            button.pack(side="left", padx=4)
            if text == "Approvals":
                self.approvals_button = button

        tk.Label(self.root, text="Recent transactions", font=("Segoe UI", 11, "bold"),
                 bg=BG, anchor="w").pack(fill="x", padx=22)
        frame = tk.Frame(self.root, bg=BG)
        frame.pack(fill="both", expand=True, padx=22, pady=(4, 16))
        columns = ("time", "details", "amount", "fee", "balance", "ref")
        self.table = ttk.Treeview(frame, columns=columns, show="headings", height=10)
        for col, width in zip(columns, (110, 150, 80, 50, 80, 90)):
            self.table.heading(col, text=col.title())
            self.table.column(col, width=width, anchor="center")
        self.table.tag_configure("in", foreground=GREEN)
        self.table.tag_configure("out", foreground=RED)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.refresh_dashboard()

    def switch_to(self, phone):
        """Move to another account without logging in again."""
        account = self.accounts.get(phone)
        if account is None or account is self.current:
            return
        self.current = account
        self.show_balance = False            # hide the new account's balance by default
        self.show_dashboard()

    def toggle_balance(self):
        self.show_balance = not self.show_balance
        self.refresh_dashboard()

    def refresh_dashboard(self):
        account = self.current
        self.info_label.config(
            text=f"{account.display_name()} · {account.phone} · {account.account_type()}")
        self.balance_label.config(
            text=f"GH₵ {account.balance:,.2f}" if self.show_balance else "GH₵ ••••••")
        self.toggle_button.config(text="Hide" if self.show_balance else "Show")
        waiting = len(account.pending)
        self.approvals_button.config(text=f"Approvals ({waiting})" if waiting else "Approvals")

        self.table.delete(*self.table.get_children())
        for t in reversed(account.history):
            sign = "+" if t.is_credit else "-"
            details = f"{t.kind} {t.note}".strip()
            self.table.insert("", "end", tags=("in" if t.is_credit else "out",),
                              values=(t.time, details, f"{sign}{t.amount:.2f}",
                                      f"{t.fee:.2f}", f"{t.balance_after:.2f}", t.ref))

    # ----- transactions -----

    def read_amount(self, text):
        """Read an amount as a float, or raise ValueError."""
        cleaned = text.strip().replace(",", "")
        try:
            return float(cleaned)
        except ValueError:
            raise ValueError(f"'{text.strip()}' is not a valid amount") from None

    def find_recipient(self, text):
        number = text.strip().replace(" ", "")
        if not (number.isdigit() and len(number) == 10):
            raise ValueError("Enter a valid 10-digit mobile number")
        if number not in self.accounts:
            raise ValueError(f"No MoMo account with number {number}")
        return self.accounts[number]

    def on_cash_out(self):
        """Cash Out: enter your PIN first, then the Allow Cashout / Done window opens."""
        pin = simpledialog.askstring("Cash Out", "Enter your PIN:", show="•", parent=self.root)
        if pin is None:                                   # cancelled
            return
        ok, _ = self.attempt(self.root, lambda: self.current.check_pin(pin))
        if not ok:                                        # wrong PIN or locked account
            return
        CashOutDialog(self)

    def attempt(self, parent, action):
        """Run action(). On a known error show a friendly message and return (False, None)."""
        try:
            return True, action()
        except AccountLockedError as error:
            messagebox.showerror("Account locked", str(error), parent=parent)
            self.show_login()                # kicks the user out (closes any pop-ups)
        except PinError as error:
            messagebox.showerror("Wrong PIN", str(error), parent=parent)
        except InsufficientFundsError as error:
            messagebox.showerror("Insufficient funds", str(error), parent=parent)
        except ValueError as error:
            messagebox.showerror("Check your input", str(error), parent=parent)
        return False, None

    def prepare(self, kind, amount_text, phone_text, pin, network=None):
        """Check everything (including the PIN) before asking for confirmation."""
        account = self.current
        amount = self.read_amount(amount_text)
        account.check_amount(amount)
        other = None
        if kind in ("send", "request"):
            other = self.find_recipient(phone_text)
            if other is account:
                raise ValueError("You cannot send money to yourself" if kind == "send"
                                 else "You cannot request money from yourself")
        if kind == "send" and account.can_choose_network():
            if not network:
                raise ValueError("Select a network")
            if network_of(other.phone) != network:
                raise ValueError(f"{other.phone} is not on {network}. "
                                 "Check the network you selected.")
        if kind == "request" and not account.can_request_payment():
            raise ValueError("Only merchant accounts can request payments")
        if kind in ("send", "bank_out"):
            account.ensure_funds(amount)
        if kind == "bank_in":
            account.ensure_bank_funds(amount)
        account.check_pin(pin)
        return amount, other

    def execute(self, kind, amount, other):
        account = self.current
        if kind == "send":
            return account.transfer_to(other, amount)
        if kind == "request":
            return account.request_payment(other, amount)    # merchants only (checked above)
        if kind == "bank_in":
            return account.bank_to_wallet(amount)
        return account.wallet_to_bank(amount)

    def summary(self, kind, amount, other, network=None):
        fee = self.current.fee_for(amount)
        if kind == "send":
            via = f"Network: {network}\n" if network else ""
            return (f"Send GH₵{amount:.2f} to {other.display_name()} ({other.phone})?\n\n"
                    f"{via}Fee: GH₵{fee:.2f}\nTotal: GH₵{amount + fee:.2f}")
        if kind == "request":
            return f"Request GH₵{amount:.2f} from {other.display_name()} ({other.phone})?"
        if kind == "bank_in":
            return f"Move GH₵{amount:.2f} from your bank account to your wallet?"
        return (f"Move GH₵{amount:.2f} from your wallet to your bank account?\n\n"
                f"Fee: GH₵{fee:.2f}\nTotal: GH₵{amount + fee:.2f}")

    def receipt(self, kind, result, other, amount, network=None):
        if kind == "request":
            return (f"Request sent. GH₵{amount:.2f} requested from {other.display_name()} "
                    f"({other.phone}). They can approve it under Approvals.")
        tx = result
        bal = f"New balance: GH₵{self.current.balance:,.2f}. Transaction ID: {tx.ref}."
        if kind == "send":
            via = f" via {network}" if network else ""
            return (f"Confirmed. GH₵{tx.amount:.2f} sent to {other.display_name()} "
                    f"({other.phone}){via} on {tx.time}. Fee: GH₵{tx.fee:.2f}. {bal}")
        if kind == "pay":
            return (f"Confirmed. You paid GH₵{tx.amount:.2f} ({tx.note}) on {tx.time}. "
                    f"Fee: GH₵{tx.fee:.2f}. {bal}")
        if kind == "bank_in":
            return (f"Confirmed. GH₵{tx.amount:.2f} moved from your bank to your wallet "
                    f"on {tx.time}. {bal}")
        return (f"Confirmed. GH₵{tx.amount:.2f} moved from your wallet to your bank "
                f"on {tx.time}. Fee: GH₵{tx.fee:.2f}. {bal}")

    def finish(self, parent, message=None):
        """The change is made: save to disk, redraw, and optionally show a receipt."""
        try:
            save_accounts(self.accounts)
        except OSError as error:
            messagebox.showerror("Could not save", f"Your data file could not be saved:\n{error}",
                                 parent=parent)
        self.refresh_dashboard()
        if message:
            messagebox.showinfo("Transaction successful", message, parent=parent)

    def handle(self, kind, amount_text, phone_text, pin, parent, network=None):
        """Run one transaction from a dialog. Returns True if it went through."""
        ok, plan = self.attempt(parent, lambda: self.prepare(kind, amount_text, phone_text, pin, network))
        if not ok:
            return False
        amount, other = plan
        if not messagebox.askyesno("Confirm", self.summary(kind, amount, other, network), parent=parent):
            return False
        ok, result = self.attempt(parent, lambda: self.execute(kind, amount, other))
        if not ok:
            return False
        self.finish(parent, self.receipt(kind, result, other, amount, network))
        return True

    # ----- approvals -----

    def approve(self, ref, pin, parent):
        """Pay a pending request. Returns True if it went through."""
        def action():
            account = self.current
            request = account.find_request(ref)
            requester = self.accounts.get(request.requester_phone)
            if requester is None:
                raise ValueError("The merchant who sent this request no longer exists")
            account.ensure_funds(request.amount)
            account.check_pin(pin)
            return account.pay_request(request, requester), requester

        ok, result = self.attempt(parent, action)
        if ok:
            tx, requester = result
            self.finish(parent, self.receipt("pay", tx, requester, tx.amount))
        return ok

    def reject(self, ref, parent):
        def action():
            self.current.reject_request(self.current.find_request(ref))

        ok, _ = self.attempt(parent, action)
        if ok:
            self.finish(parent)
        return ok


# ---------------- Part 5: Start the app ----------------

if __name__ == "__main__":
    root = tk.Tk()
    app = MoMoApp(root)
    root.mainloop()
