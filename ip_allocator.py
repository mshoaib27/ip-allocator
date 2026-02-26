import json
import os

ENV_MAP = {
    1: "prod",
    2: "preprod",
    3: "uat",
    4: "qa",
    5: "staging",
    6: "dev",
}

CUSTOMER_MIN = 1
CUSTOMER_MAX = 254
SERVER_MIN = 11
SERVER_MAX = 254
SUBNET_MASK = "255.255.255.0"
SUBNET_CIDR = "/24"
CUSTOMER_SUBNET_MASK = "255.255.0.0"
CUSTOMER_SUBNET_CIDR = "/16"
DIVIDER = "-" * 50

COLOR_RESET = "\033[0m"
COLOR_TITLE = "\033[1;36m"
COLOR_SUCCESS = "\033[1;32m"
COLOR_ERROR = "\033[1;31m"
COLOR_WARN = "\033[1;33m"
COLOR_INFO = "\033[1;34m"


def db_path() -> str:
    return os.path.join(os.path.dirname(__file__), "ip_db.json")


def load_db(path: str) -> dict:
    if not os.path.exists(path):
        return {"next_customer_id": CUSTOMER_MIN, "customers": []}
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_db(path: str, db: dict) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(db, handle, indent=2, sort_keys=True)


def find_customer(db: dict, name: str) -> dict | None:
    for customer in db.get("customers", []):
        if customer.get("name", "").lower() == name.lower():
            return customer
    return None


def get_or_create_customer(db: dict, name: str) -> tuple[dict, bool]:
    existing = find_customer(db, name)
    if existing:
        return existing, False

    next_id = db.get("next_customer_id", CUSTOMER_MIN)
    if next_id > CUSTOMER_MAX:
        raise ValueError("No available customer IDs in range 1-254.")

    customer = {"id": next_id, "name": name, "envs": {}}
    db.setdefault("customers", []).append(customer)
    db["next_customer_id"] = next_id + 1
    return customer, True


def create_customer(db: dict, name: str) -> dict:
    existing = find_customer(db, name)
    if existing:
        raise ValueError("Customer already exists.")

    customer, _ = get_or_create_customer(db, name)
    return customer


def parse_env_id(value: str) -> int:
    try:
        env_id = int(value)
    except ValueError as exc:
        raise ValueError("Environment must be a number 1-6.") from exc

    if env_id not in ENV_MAP:
        raise ValueError("Environment must be one of 1-6.")
    return env_id


def parse_count(value: str) -> int:
    try:
        count = int(value)
    except ValueError as exc:
        raise ValueError("Server count must be a positive number.") from exc

    if count <= 0:
        raise ValueError("Server count must be a positive number.")
    return count


def allocate_servers(customer: dict, env_id: int, count: int) -> list[int]:
    env_key = str(env_id)
    envs = customer.setdefault("envs", {})
    env = envs.setdefault(env_key, {"servers": []})

    existing = set(env.get("servers", []))
    available = [
        server
        for server in range(SERVER_MIN, SERVER_MAX + 1)
        if server not in existing
    ]

    if len(available) < count:
        raise ValueError("Not enough free server IPs in this env.")

    allocated = available[:count]
    env["servers"] = sorted(existing.union(allocated))
    return allocated


def format_ip(customer_id: int, env_id: int, server_id: int) -> str:
    return f"10.{customer_id}.{env_id}.{server_id}"


def format_subnet(customer_id: int, env_id: int) -> str:
    return f"10.{customer_id}.{env_id}.0{SUBNET_CIDR}"


def style_text(text: str, color: str) -> str:
    return f"{color}{text}{COLOR_RESET}"


def print_envs() -> None:
    for env_id, env_name in ENV_MAP.items():
        print(f"  {env_id} = {env_name}")


def print_envs_with_subnets(customer: dict) -> None:
    for env_id, env_name in ENV_MAP.items():
        subnet = format_subnet(customer["id"], env_id)
        print(f"  {env_id} = {env_name} -> {subnet}")


def list_customer(customer: dict) -> None:
    print(f"Customer {customer['name']} (ID {customer['id']})")
    print(f"  Subnet: {SUBNET_CIDR} ({SUBNET_MASK})")
    envs = customer.get("envs", {})
    if not envs:
        print("  No allocations yet.")
        return

    for env_key in sorted(envs.keys(), key=int):
        servers = envs[env_key].get("servers", [])
        if not servers:
            continue
        env_id = int(env_key)
        env_name = ENV_MAP.get(env_id, "unknown")
        print(f"  {env_id} - {env_name}: {len(servers)} server(s)")
        print(f"    Subnet: {format_subnet(customer['id'], env_id)}")
        for server_id in servers:
            print(f"    {format_ip(customer['id'], env_id, server_id)}")


def list_all(db: dict) -> None:
    customers = db.get("customers", [])
    if not customers:
        print(style_text("No customers found.", COLOR_WARN))
        return

    for customer in sorted(customers, key=lambda c: c["id"]):
        list_customer(customer)


def list_customers_brief(db: dict) -> list[dict]:
    customers = sorted(db.get("customers", []), key=lambda c: c["id"])
    if not customers:
        print(style_text("No customers available yet.", COLOR_WARN))
        return []

    print("Existing customers:")
    for index, customer in enumerate(customers, start=1):
        print(f"  {index} = {customer['name']} (ID {customer['id']})")
    return customers


def print_customer_network_summary(customer: dict) -> None:
    print(f"Customer IP prefix: 10.{customer['id']}.x.x")
    print(
        f"Customer subnet: 10.{customer['id']}.0.0{CUSTOMER_SUBNET_CIDR} "
        f"({CUSTOMER_SUBNET_MASK})"
    )
    print("Customer subnets by environment:")
    print_envs_with_subnets(customer)


def print_helper_intro() -> None:
    print("\nHelper: Use this format -> 10.customer.env.server")
    print(f"Helper: Subnet for all allocations is {SUBNET_CIDR} ({SUBNET_MASK})")
    print("Helper: Customer IDs auto-increment; env IDs are fixed.")


def print_help() -> None:
    print("\nHelp:")
    print("  Add customer: choose 'Add server IPs' and enter a new name.")
    print("  Add server: choose 'Add server IPs' and enter server count.")
    print(f"  Subnet: {SUBNET_CIDR} ({SUBNET_MASK})")
    print("  Show customer: choose 'Show one customer'.")
    print("  Show available env: choose 'Show environments'.")


def prompt_non_empty(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print(style_text("Input is required.", COLOR_WARN))


def prompt_choice(prompt: str, choices: set[str]) -> str:
    while True:
        value = input(prompt).strip()
        if value in choices:
            return value
        print(style_text("Invalid choice.", COLOR_WARN))


def prompt_yes_no(prompt: str) -> bool:
    while True:
        value = input(prompt).strip().lower()
        if value in {"yes", "y"}:
            return True
        if value in {"no", "n"}:
            return False
        print(style_text("Enter yes or no.", COLOR_WARN))


def select_or_create_customer(db: dict) -> dict:
    customers = list_customers_brief(db)
    if not customers:
        name = prompt_non_empty("New customer name: ")
        customer = create_customer(db, name)
        print_customer_network_summary(customer)
        return customer

    print("  N = Create a new customer")
    while True:
        choice = input("Select customer number or N: ").strip().lower()
        if choice == "n":
            name = prompt_non_empty("New customer name: ")
            customer = create_customer(db, name)
            print_customer_network_summary(customer)
            return customer
        if choice.isdigit():
            index = int(choice)
            if 1 <= index <= len(customers):
                return customers[index - 1]
        print(style_text("Invalid selection.", COLOR_WARN))


def main() -> None:
    path = db_path()
    db = load_db(path)

    while True:
        print(f"\n{DIVIDER}")
        print(style_text("IP Allocation Console", COLOR_TITLE))
        # print(f"DB: {path}")
        # print(f"Subnet: {SUBNET_CIDR} ({SUBNET_MASK})")
        print(DIVIDER)
        print("  1 = Add customer")
        print("  2 = Add server IPs")
        print("  3 = Show customer")
        print("  4 = Show all customers")
        print("  5 = Delete customer")
        print("  6 = Show environments")
        # print("  7 = Help")
        print("  8 = Exit")
        choice = prompt_choice("Select 1-8: ", {str(i) for i in range(1, 9)})

        if choice == "1":
            print(style_text(f"\n{DIVIDER}\nAdd Customer\n{DIVIDER}", COLOR_TITLE))
            name = prompt_non_empty("New customer name: ")

            try:
                customer = create_customer(db, name)
            except ValueError as exc:
                print(style_text(f"Error: {exc}", COLOR_ERROR))
                continue

            save_db(path, db)
            print(
                style_text(
                    f"Customer created: {customer['name']} (ID {customer['id']})",
                    COLOR_SUCCESS,
                )
            )
            print_customer_network_summary(customer)

        elif choice == "2":
            print(style_text(f"\n{DIVIDER}\nAdd Server IPs\n{DIVIDER}", COLOR_TITLE))
            print_helper_intro()
            try:
                customer = select_or_create_customer(db)
                print(f"Selected customer: {customer['name']} (ID {customer['id']})")

                print("Choose environment:")
                print_envs()
                env_input = prompt_non_empty("Environment number (1-6): ")
                count_input = prompt_non_empty("How many servers? ")

                env_id = parse_env_id(env_input)
                count = parse_count(count_input)
                allocated = allocate_servers(customer, env_id, count)
            except ValueError as exc:
                print(style_text(f"Error: {exc}", COLOR_ERROR))
                continue

            save_db(path, db)
            print("Allocated IPs:")
            for server_id in allocated:
                print(f"  {format_ip(customer['id'], env_id, server_id)}")
            print(f"Subnet: {format_subnet(customer['id'], env_id)}")
            print(f"Subnet mask: {SUBNET_MASK}")

        elif choice == "3":
            print(style_text(f"\n{DIVIDER}\nShow Customer\n{DIVIDER}", COLOR_TITLE))
            name = prompt_non_empty("Customer name: ")

            customer = find_customer(db, name)
            if not customer:
                print(style_text("Customer not found.", COLOR_WARN))
                continue
            list_customer(customer)

        elif choice == "4":
            print(style_text(f"\n{DIVIDER}\nAll Customers\n{DIVIDER}", COLOR_TITLE))
            list_all(db)

        elif choice == "5":
            print(style_text(f"\n{DIVIDER}\nDelete Customer\n{DIVIDER}", COLOR_TITLE))
            name = prompt_non_empty("Customer name to delete: ")

            customer = find_customer(db, name)
            if not customer:
                print(style_text("Customer not found.", COLOR_WARN))
                continue

            if not prompt_yes_no(
                f"Delete customer {customer['name']} (ID {customer['id']})? (yes/no): "
            ):
                print(style_text("Delete canceled.", COLOR_WARN))
                continue

            db["customers"] = [c for c in db.get("customers", []) if c != customer]
            save_db(path, db)
            print(style_text("Customer deleted.", COLOR_SUCCESS))

        elif choice == "6":
            print(
                style_text(f"\n{DIVIDER}\nAvailable Environments\n{DIVIDER}", COLOR_TITLE)
            )
            try:
                customer = select_or_create_customer(db)
            except ValueError as exc:
                print(style_text(f"Error: {exc}", COLOR_ERROR))
                continue

            save_db(path, db)
            print(f"Customer: {customer['name']} (ID {customer['id']})")
            print("Available environments with subnets:")
            print_envs_with_subnets(customer)

        elif choice == "7":
            print(style_text(f"\n{DIVIDER}\nHelp\n{DIVIDER}", COLOR_TITLE))
            print_help()
            print("Available environments:")
            print_envs()

        elif choice == "8":
            break

        else:
            print(style_text("Invalid choice.", COLOR_WARN))


if __name__ == "__main__":
    main()
