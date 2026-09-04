#!/usr/bin/env python3
# mpesa_tracker/set_goal.py
# interactive, run it directly or via mpesa_ctl.sh. overwrites the
# existing goal if one is set, prints the old one first so you do not
# lose track of what you are replacing.

import goals


def main():
    existing = goals.load_goal()
    if existing:
        print(f"current goal: {existing['name']}, target Ksh {existing['target_amount']:,.0f} "
              f"by {existing['target_date']}")
        print("this will replace it.\n")

    name = input("goal name (e.g. emergency fund): ").strip()
    target_amount = float(input("target amount, Ksh: ").strip())
    target_date = input("target date, YYYY-MM-DD: ").strip()

    goal = goals.save_goal(name, target_amount, target_date)
    print(f"\nsaved: {goal['name']}, Ksh {goal['target_amount']:,.0f} by {goal['target_date']}")
    print(f"tracking against type(s): {', '.join(goal['savings_types'])}")
    print("note: this counts all mshwari_transfer_out, not specifically Lock Savings, "
          "until we have a real Lock Savings sms to build a dedicated pattern from.")


if __name__ == "__main__":
    main()
