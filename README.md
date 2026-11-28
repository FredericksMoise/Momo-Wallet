# MoMo Wallet

A mobile money wallet simulator written in Python with a Tkinter interface. It has personal and merchant accounts, PIN login, money transfers across mobile networks, merchant payment requests that customers approve, and a simulated bank link.

## Features

**Accounts**
- **Personal accounts** pay no fees.
- **Merchant accounts** pay a 1% fee on money going out (sending money and moving money to the bank) and can request payments from customers.
- Balances, history and PINs are private attributes, exposed only through read-only properties.

**Security**
- Login with a mobile number and PIN.
- PINs are stored as salted PBKDF2-SHA256 hashes (100,000 rounds), never as plain text.
- An account locks after 3 wrong PINs, until the app is restarted.
- Every transaction asks for the PIN again, then shows a confirmation screen with the fee and total.
- The balance is hidden (`GH₵ ••••••`) until you press **Show**.

**Money**
- **Send Money:** personal accounts choose the network (MTN MoMo, Telecel Cash or AT Money). The recipient's number must belong to that network, judged by its prefix.
- **Approvals:** merchants use **Request Payment** to ask a customer to pay. The request waits in the customer's **Approvals**, where they approve it with their PIN or reject it. No money moves until it is approved.
- **Bank Services:** move money between the wallet and a simulated linked bank account (**Bank to Wallet** and **Wallet to Bank**).
- **Cash Out:** enter your PIN, then tap **Allow Cashout**. The window confirms "Cashout allowed" and offers a **Go to Approvals** button. This demonstrates the "allow" step only and does not move money.
- There is no self-service Cash In, because on a real network an agent or your bank puts money in.

**Records**
- SMS-style receipts with a 10-digit transaction ID. The sender and receiver share the same ID.
- A history table with credits in green and debits in red.
- Everything is saved to `momo_data.json` after each change.

**Safety checks**
- Amounts that are zero, negative, `nan` or `inf` are rejected.
- You cannot send money to yourself.
- A transfer is validated before any money moves, so it cannot fail halfway.
- A damaged data file is renamed to `momo_data.bak` instead of being overwritten.

## Requirements

- Python 3.9 or newer (developed and tested on 3.12)
- Tkinter, which comes with Python on Windows and macOS. On Debian/Ubuntu: `sudo apt install python3-tk`

There are no other dependencies: the app uses only the Python standard library.

**To try it out**
1. Log in to a personal account.
2. Open **Approvals** to see the waiting request, and approve it with your PIN.
3. Use **Send Money**, choose a network, and send to another demo number.
4. Log out and log in as the other account to see the money arrive.
5. Log in as the merchant to see the **Request Payment** button.

**To reset everything,** close the app and delete `momo_data.json`. Delete it as well after changing `demo_accounts()`, because the saved file is loaded instead of the demo list.

## How the code is organised

| Part | What it is |
|---|---|
| `InsufficientFundsError`, `PinError`, `WrongPinError`, `AccountLockedError` | Custom exceptions, so the interface can tell problems apart |
| `Transaction` | One line in an account's history |
| `PaymentRequest` | A merchant's request, waiting for a customer's approval |
| `Account` | A personal account: deposit, withdraw, transfer, bank services, PIN check |
| `MerchantAccount(Account)` | Inherits everything and overrides `fee_for`, `account_type`, `display_name` and `can_request_payment`. It adds `request_payment` |
| `account_from_dict`, `load_accounts`, `save_accounts` | Saving to and loading from JSON. The factory builds the right class from the saved `"type"` |
| `network_of`, `NETWORKS` | Works out which network a number belongs to |
| `MoMoApp` and the dialog classes | The Tkinter interface |

**Object-oriented ideas shown**
- **Inheritance and polymorphism:** `withdraw()` calls `self.fee_for()`, so it charges 0% or 1% with no `if` statements. The interface asks `can_request_payment()` to decide whether to show the Request Payment button.
- **Encapsulation:** state lives in `_balance`, `_history`, `_pin_hash` and similar attributes. `account.balance = 5` raises an `AttributeError`, and `history` returns a copy.
- **Custom exceptions:** the interface catches `InsufficientFundsError` and `PinError` separately and shows a suitable message.
- **Separation of concerns:** the model classes know nothing about Tkinter, so you can import and test them without opening a window.

## Limitations

- It is a single-user desktop demo: there is no server, no real authentication service, and the data is a plain JSON file.
- PIN hashes use the phone number as the salt, which is fine for a demo but not for a real system.
- The account lock is not saved, so restarting the app unlocks it.
- Network detection uses number prefixes only and ignores number portability between networks.
- Money is stored as floats and rounded to 2 decimal places. A real system would use `Decimal` or whole pesewas.

## Author

<Fredericks Moise Naabah>
