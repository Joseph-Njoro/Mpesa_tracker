# mpesa_tracker/patterns.py
# edit this file when safaricom changes wording or a new type shows up in
# the unparsed table. everything else is untouched.
#
# each entry is (type_name, compiled_regex, extractor).
# extractor takes the match and returns a dict of normalized fields.
# first pattern to match wins, put specific patterns before general ones.
#
# direction meaning:
#   in    money entered the M-PESA balance
#   out   money left the M-PESA balance
#   none  informational or failed, no actual movement, excluded from
#         totals in export_ledger.py automatically
#
# built from patterns.py v1 (5 types) plus a real 2872-message unparsed
# sample reviewed on 2026-09-03, see README for how these were sourced.

import re

# tolerant of "Ksh40.00", "Ksh 40.00", "Ksh.0.00", "Ksh23,670.69", "Ksh500"
AMT = r"Ksh\.?\s*([\d,]+(?:\.\d{1,2})?)"
AMT_KSH_CAPS = r"KSH\s*([\d,]+(?:\.\d{1,2})?)"  # "Failed." messages shout in caps
DATE_TIME = r"\d{1,2}/\d{1,2}/\d{2,4}\s+at\s+[\d:]+\s*[AP]M"


def _num(s):
    return float(s.replace(",", ""))


# --- money movement, personal and business ---

def extract_sent_paybill(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "extra": {"account_ref": m.group(3)},
        "balance_after": _num(m.group(4)),
        "transaction_cost": _num(m.group(5)),
        "direction": "out",
    }


def extract_sent_person(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "transaction_cost": _num(m.group(4)),
        "direction": "out",
    }


def extract_sent(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "transaction_cost": _num(m.group(4)),
        "direction": "out",
    }


def extract_received(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "direction": "in",
    }


# --- fuliza ---

def extract_fuliza_loan(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "Fuliza",
        "extra": {
            "fee": _num(m.group(2)),
            "fuliza_outstanding": _num(m.group(3)),
            "due_date": m.group(4),
        },
        "direction": "in",
    }


def extract_fuliza_repay(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "Fuliza",
        "balance_after": _num(m.group(4)),
        "extra": {"repay_type": m.group(2), "fuliza_limit_remaining": _num(m.group(3))},
        "direction": "out",
    }


def extract_fuliza_limit_update(m):
    return {"counterparty": "Fuliza", "extra": {"new_limit": _num(m.group(1))}, "direction": "none"}


# --- m-shwari ---

def extract_mshwari_transfer_in(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "M-Shwari",
        "balance_after": _num(m.group(3)),
        "transaction_cost": _num(m.group(4)),
        "extra": {"mshwari_balance": _num(m.group(2))},
        "direction": "in",
    }


def extract_mshwari_transfer_out(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "M-Shwari",
        "balance_after": _num(m.group(2)),
        "transaction_cost": _num(m.group(4)),
        "extra": {"mshwari_balance": _num(m.group(3))},
        "direction": "out",
    }


def extract_mshwari_deposit_balance(m):
    return {
        "counterparty": "M-Shwari",
        "extra": {"mshwari_deposit_balance": _num(m.group(1))},
        "direction": "none",
    }


def extract_mshwari_lock_savings(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "Lock Savings",
        "balance_after": _num(m.group(2)),
        "extra": {"lock_savings_balance": _num(m.group(3))},
        "direction": "out",
    }


# --- other transaction types ---

def extract_airtime(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "Airtime",
        "balance_after": _num(m.group(2)),
        "transaction_cost": _num(m.group(3)),
        "direction": "out",
    }


def extract_withdrawal_loan(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "direction": "in",
    }


def extract_withdraw_agent(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "transaction_cost": _num(m.group(4)),
        "direction": "out",
    }


def extract_give_cash(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "direction": "in",
    }


def extract_bank_mpesa_payment(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "extra": {"mpesa_ref": m.group(3)},
        "direction": "out",
    }


def extract_balance_inquiry(m):
    return {
        "counterparty": None,
        "balance_after": _num(m.group(1)),
        "extra": {"business_account_balance": _num(m.group(2))},
        "direction": "none",
    }


# --- failed and cancelled, no real money movement ---

def extract_failed_fuliza(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": None,
        "balance_after": _num(m.group(2)),
        "extra": {"fuliza_limit_remaining": _num(m.group(3)), "reason": "insufficient_funds"},
        "direction": "none",
    }


def extract_failed_no_fuliza(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": None,
        "balance_after": _num(m.group(2)),
        "extra": {"reason": "insufficient_funds"},
        "direction": "none",
    }


def extract_failed_pay_merchant(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": m.group(2).strip(),
        "balance_after": _num(m.group(3)),
        "extra": {"reason": "insufficient_funds"},
        "direction": "none",
    }


def extract_failed_mshwari_withdraw(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": "M-Shwari",
        "extra": {"mshwari_available_balance": _num(m.group(2)), "reason": "insufficient_funds"},
        "direction": "none",
    }


def extract_cancelled(m):
    return {
        "amount": _num(m.group(1)),
        "counterparty": None,
        "balance_after": _num(m.group(2)),
        "extra": {"reason": "cancelled"},
        "direction": "none",
    }


def extract_no_amount(reason):
    def _extract(m):
        return {"counterparty": None, "extra": {"reason": reason}, "direction": "none"}
    return _extract


def extract_reversal_notice(m):
    return {"counterparty": None, "extra": {"reversed_txn_code": m.group(1)}, "direction": "none"}


def extract_promo(m):
    return {"counterparty": None, "extra": {"reason": "promo"}, "direction": "none"}


PATTERNS = [
    (
        "sent_paybill",
        re.compile(
            AMT + r"\s+sent to\s+(.+?)\s+for account\s+(\S+)\s+on\s+" + DATE_TIME
            + r"\.?\s*New M-PESA balance is\s*" + AMT + r"\.\s*Transaction cost,?\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_sent_paybill,
    ),
    (
        "sent_person",
        re.compile(
            AMT + r"\s+sent to\s+(.+?)\s+on\s+" + DATE_TIME
            + r"\.?\s*New M-PESA balance is\s*" + AMT + r"\.\s*Transaction cost,?\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_sent_person,
    ),
    (
        "sent",
        re.compile(
            AMT + r"\s+paid to\s+(.+?)\.\s+on\s+" + DATE_TIME
            + r".*?New M-PESA balance is\s*" + AMT + r"\.\s*Transaction cost,?\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_sent,
    ),
    (
        "received",
        re.compile(
            r"You have received\s*" + AMT + r"\s+from\s+(.+?)\s+on\s+" + DATE_TIME
            + r"\s+New M-PESA balance is\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_received,
    ),
    (
        "fuliza_loan",
        re.compile(
            r"Fuliza M-PESA amount is\s*" + AMT + r"\.\s*(?:Access Fee|Interest) charged\s*" + AMT
            + r"\.\s*Total Fuliza M-PESA outstanding amount is\s*" + AMT
            + r"\s+due on\s+(\d{1,2}/\d{1,2}/\d{2,4})",
            re.IGNORECASE,
        ),
        extract_fuliza_loan,
    ),
    (
        "fuliza_repay",
        re.compile(
            AMT + r"\s+from your M-PESA has been used to (partially|fully) pay your outstanding"
            r" Fuliza M-PESA\.\s*(?:Your\s+)?[Aa]vailable Fuliza M-PESA limit is\s*" + AMT
            + r"\.\s*(?:Your\s+)?M-PESA balance is\s*(?:Ksh\s*)?([\d,]+(?:\.\d{1,2})?)",
            re.IGNORECASE,
        ),
        extract_fuliza_repay,
    ),
    (
        "fuliza_limit_update",
        re.compile(r"your Fuliza M-PESA limit is\s*" + AMT_KSH_CAPS, re.IGNORECASE),
        extract_fuliza_limit_update,
    ),
    (
        "mshwari_transfer_in",
        re.compile(
            AMT + r"\s+transferred from M-Shwari account on\s+" + DATE_TIME
            + r"\.\s*M-Shwari balance is\s*" + AMT + r"\s*\.?\s*M-PESA balance is\s*"
            + AMT + r"\s*\.?\s*Transaction cost\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_mshwari_transfer_in,
    ),
    (
        "mshwari_lock_savings",
        re.compile(
            AMT + r"\s+transfered to Lock Savings Account on\s+" + DATE_TIME
            + r"\.\s*M-PESA balance is\s*" + AMT
            + r"\.\s*Lock Savings Account balance is\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_mshwari_lock_savings,
    ),
    (
        "mshwari_transfer_out",
        re.compile(
            AMT + r"\s+transferred to M-Shwari account on\s+" + DATE_TIME
            + r"\.\s*M-PESA balance is\s*" + AMT
            + r"\s*\.?\s*New M-Shwari saving account balance is\s*" + AMT
            + r"\.\s*Transaction cost\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_mshwari_transfer_out,
    ),
    (
        "mshwari_deposit_balance",
        re.compile(
            r"Your M-Shwari Deposit Account balance is\s*" + AMT + r"\s*\.?\s*Transaction cost\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_mshwari_deposit_balance,
    ),
    (
        "airtime",
        re.compile(
            r"bought\s*" + AMT + r"\s+of airtime on.*?New M-PESA balance is\s*" + AMT
            + r"\.\s*Transaction cost,?\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_airtime,
    ),
    (
        "withdrawal_loan",
        re.compile(
            r"You have withdrawn\s*Kshs?\.?\s*([\d,]+\.\d{1,2})\s+(.+?)\s+to your M-pesa on.*?"
            r"Wallet balance is\s*Kshs?\.?\s*([\d,]+\.\d{1,2})",
            re.IGNORECASE | re.DOTALL,
        ),
        extract_withdrawal_loan,
    ),
    (
        "withdraw_agent",
        re.compile(
            r"Withdraw\s*" + AMT + r"\s+from\s+(.+?)\s+New M-PESA balance is\s*" + AMT
            + r"\.\s*Transaction cost,?\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_withdraw_agent,
    ),
    (
        "give_cash",
        re.compile(
            r"Give\s*" + AMT + r"\s+cash to\s+(.+?)\s+New M-PESA balance is\s*" + AMT,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_give_cash,
    ),
    (
        "bank_mpesa_payment",
        re.compile(
            r"Your M-Pesa payment of KES\s*([\d,]+\.\d{1,2})\s+to\s+(.+?)\s+was successful on.*?"
            r"M-Pesa Ref:\s*(\w+)",
            re.IGNORECASE | re.DOTALL,
        ),
        extract_bank_mpesa_payment,
    ),
    (
        "balance_inquiry",
        re.compile(
            r"Your account balance was:\s*M-PESA Account\s*:\s*" + AMT
            + r"\s*Business Account\s*:\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_balance_inquiry,
    ),
    (
        "failed_fuliza",
        re.compile(
            r"Failed\.\s*Insufficient funds.*?to send\s*" + AMT_KSH_CAPS
            + r"\.\s*Your M-PESA balance\s*" + AMT_KSH_CAPS
            + r"\.\s*Available Fuliza M-PESA limit\s*" + AMT_KSH_CAPS,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_failed_fuliza,
    ),
    (
        "failed_insufficient",
        re.compile(
            r"Failed\.\s*Insufficient funds in your M-PESA account to send\s*" + AMT_KSH_CAPS
            + r".*?Your M-PESA balance is\s*" + AMT_KSH_CAPS,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_failed_no_fuliza,
    ),
    (
        "failed_pay_merchant",
        re.compile(
            r"Failed\.\s*You do not have enough money in your M-PESA account to pay\s*"
            + AMT_KSH_CAPS + r"\s+to\s+(.+?)\.\s*Your M-PESA balance is\s*" + AMT_KSH_CAPS,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_failed_pay_merchant,
    ),
    (
        "failed_mshwari_withdraw",
        re.compile(
            r"Failed\.\s*You have insufficient funds in your M-Shwari account to withdraw\s*"
            + AMT + r"\.\s*Your M-Shwari account available balance is\s*" + AMT,
            re.IGNORECASE,
        ),
        extract_failed_mshwari_withdraw,
    ),
    (
        "cancelled",
        re.compile(
            r"You have cancelled the transaction of\s*" + AMT_KSH_CAPS
            + r".*?Your M-PESA balance is\s*" + AMT_KSH_CAPS,
            re.IGNORECASE | re.DOTALL,
        ),
        extract_cancelled,
    ),
    (
        "wrong_pin",
        re.compile(r"you have entered the wrong PIN", re.IGNORECASE),
        extract_no_amount("wrong_pin"),
    ),
    (
        "system_notice",
        re.compile(
            r"(M-PESA is unable to process your request|transaction cannot be completed at this"
            r" time|transaction is currently underway)",
            re.IGNORECASE,
        ),
        extract_no_amount("system_notice"),
    ),
    (
        "reversal_notice",
        re.compile(r"the M-PESA reversal request for transaction\s*(\w+)\s*was successful", re.IGNORECASE),
        extract_reversal_notice,
    ),
    (
        "promo",
        re.compile(
            r"(Send money with confidence! M-PESA App shows the recipient|Pay with confidence! "
            r"M-PESA App shows Till or Paybill|Buy Airtel Airtime using M-Pesa Paybill)",
            re.IGNORECASE,
        ),
        extract_promo,
    ),
]


def parse_body(body):
    """
    returns (type_name, fields_dict) on match, or (None, None) if nothing
    in the registry matches. caller is responsible for logging the miss.
    """
    for type_name, pattern, extractor in PATTERNS:
        m = pattern.search(body)
        if m:
            fields = extractor(m)
            return type_name, fields
    return None, None
