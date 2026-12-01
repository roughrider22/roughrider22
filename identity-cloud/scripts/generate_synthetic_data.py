#!/usr/bin/env python3
"""Synthetic VPN User Data Generator.

Generates 500 realistic, RFC 2606 compliant user records for Entra ID SAML
and MFA migration testing without using real PII.
"""

import csv
import random
from pathlib import Path

FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Christopher", "Karen", "Charles", "Lisa", "Daniel", "Nancy",
    "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", "Donald", "Ashley",
    "Steven", "Kimberly", "Paul", "Emily", "Andrew", "Donna", "Joshua", "Michelle",
    "Kenneth", "Carol", "Kevin", "Amanda", "Brian", "Dorothy", "George", "Melissa",
    "Timothy", "Deborah", "Ronald", "Stephanie", "Edward", "Rebecca", "Jason", "Sharon",
    "Jeffrey", "Laura", "Ryan", "Cynthia", "Jacob", "Kathleen", "Gary", "Amy",
    "Nicholas", "Angela", "Eric", "Shirley", "Jonathan", "Anna", "Stephen", "Brenda",
    "Larry", "Pamela", "Justin", "Emma", "Scott", "Nicole", "Brandon", "Helen",
    "Benjamin", "Samantha", "Samuel", "Katherine", "Gregory", "Christine", "Alexander", "Debra",
    "Frank", "Rachel", "Patrick", "Carolyn", "Raymond", "Janet", "Jack", "Maria",
    "Dennis", "Heather", "Jerry", "Diane", "Tyler", "Julie", "Aaron", "Joyce",
    "Jose", "Victoria", "Adam", "Kelly", "Nathan", "Christina", "Henry", "Lauren",
    "Douglas", "Joan", "Zachary", "Evelyn", "Peter", "Olivia", "Kyle", "Judith",
    "Noah", "Megan", "Ethan", "Cheryl", "Jeremy", "Martha", "Christian", "Andrea",
    "Walter", "Frances", "Keith", "Hannah", "Austin", "Jacqueline", "Roger", "Ann",
    "Terry", "Gloria", "Sean", "Jean", "Gerald", "Kathryn", "Carl", "Alice",
    "Dylan", "Teresa", "Harold", "Sara", "Jordan", "Janice", "Jesse", "Doris",
    "Bryan", "Madison", "Lawrence", "Julia", "Arthur", "Grace", "Gabriel", "Judy",
    "Bruce", "Abigail", "Logan", "Marie", "Billy", "Denise", "Joe", "Beverly",
    "Alan", "Amber", "Juan", "Theresa", "Elijah", "Marilyn", "Willie", "Danielle",
    "Albert", "Diana", "Wayne", "Brittany", "Randy", "Natalie", "Mason", "Sophia",
    "Vincent", "Rose", "Liam", "Isabella", "Roy", "Alexis", "Bobby", "Kayla",
    "Caleb", "Charlotte", "Bradley", "Valerie", "Russell", "Monica", "Lucas", "Kayla",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas",
    "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White",
    "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
    "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
    "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker",
    "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris", "Morales", "Murphy",
    "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", "Peterson", "Bailey",
    "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson",
    "Watson", "Brooks", "Chavez", "Wood", "James", "Bennett", "Gray", "Mendoza",
    "Ruiz", "Hughes", "Price", "Alvarez", "Castillo", "Sanders", "Patel", "Myers",
    "Long", "Ross", "Foster", "Jimenez", "Powell", "Jenkins", "Perry", "Russell",
    "Sullivan", "Bell", "Coleman", "Butler", "Henderson", "Barnes", "Gonzales", "Fisher",
    "Vasquez", "Simmons", "Romero", "Jordan", "Patterson", "Alexander", "Hamilton", "Graham",
    "Reynolds", "Griffin", "Wallace", "Moreno", "West", "Cole", "Hayes", "Bryant",
    "Herrera", "Gibson", "Ellis", "Tran", "Medina", "Aguilar", "Stevens", "Murray",
    "Ford", "Castro", "Marshall", "Owens", "Harrison", "Fernandez", "McDonald", "Woods",
    "Washington", "Kennedy", "Wells", "Vargas", "Henry", "Chen", "Freeman", "Webb",
    "Tucker", "Guzman", "Burns", "Crawford", "Olson", "Simpson", "Porter", "Hunter",
]

DEPARTMENTS = [
    ("Engineering", "VPN-Engineers", "Engineering"),
    ("DevOps", "VPN-Engineers", "Engineering"),
    ("Cloud Architecture", "VPN-Engineers", "Engineering"),
    ("Information Security", "VPN-Admins", "Admin"),
    ("IT Infrastructure", "VPN-Admins", "Admin"),
    ("Systems Administration", "VPN-Admins", "Admin"),
    ("Finance", "VPN-Standard", "Standard"),
    ("Human Resources", "VPN-Standard", "Standard"),
    ("Marketing", "VPN-Standard", "Standard"),
    ("Sales", "VPN-Standard", "Standard"),
    ("Legal & Compliance", "VPN-Standard", "Standard"),
    ("Customer Support", "VPN-Standard", "Standard"),
    ("Product Management", "VPN-Standard", "Standard"),
]

DOMAIN = "corp.example.com"


def generate_records(count: int = 500, seed: int = 42) -> list[dict[str, str]]:
    """Generate deterministic synthetic records."""
    rng = random.Random(seed)
    records: list[dict[str, str]] = []
    seen_upns: set[str] = set()

    dept_weights = [
        18, 8, 4,   # Engineering / DevOps / Cloud (30%)
        5, 5, 5,    # Security / IT / SysAdmin (15%)
        9, 8, 8, 12, 5, 8, 5  # Standard business units (55%)
    ]

    while len(records) < count:
        fn = rng.choice(FIRST_NAMES)
        ln = rng.choice(LAST_NAMES)
        dept, target_grp, profile = rng.choices(DEPARTMENTS, weights=dept_weights)[0]

        base_upn = f"{fn.lower()}.{ln.lower()}"
        upn = f"{base_upn}@{DOMAIN}"
        counter = 1
        while upn in seen_upns:
            counter += 1
            upn = f"{base_upn}{counter}@{DOMAIN}"
        seen_upns.add(upn)

        records.append({
            "first_name": fn,
            "last_name": ln,
            "user_principal_name": upn,
            "department": dept,
            "vpn_profile": profile,
            "target_group": target_grp,
        })

    return records


def write_csv(records: list[dict[str, str]], output_path: Path) -> None:
    """Write user records to CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "first_name",
        "last_name",
        "user_principal_name",
        "department",
        "vpn_profile",
        "target_group",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    csv_file = repo_root / "data" / "vpn_users_synthetic.csv"
    records = generate_records(count=500, seed=1337)
    write_csv(records, csv_file)
    print(f"Successfully generated {len(records)} records at {csv_file}")


if __name__ == "__main__":
    main()
