# IP Allocator

A simple command-line tool for managing IP address allocations across multiple customers and environments.

## Overview

IP Allocator helps you organize and track IP address assignments for different customers and deployment environments (prod, preprod, UAT, QA, staging, dev). It uses a JSON database to persist allocations and provides an interactive menu-driven interface.

## Features

- **Customer Management**: Add, view, and delete customers
- **Server IP Allocation**: Allocate server IPs to customers in specific environments
- **Automatic ID Generation**: Customer IDs auto-increment; environment IDs are predefined
- **Flexible Allocation**: Allocate multiple server IPs at once per environment
- **IP Formatting**: Consistent IP format: `10.customer.env.server`
- **Subnet Management**: Automatic subnet calculation with CIDR notation

## IP Structure

```
10.{customer_id}.{env_id}.{server_id}
```

Where:
- **customer_id**: Ranges 1–254 (auto-assigned)
- **env_id**: 1–6 (prod, preprod, UAT, QA, staging, dev)
- **server_id**: Ranges 11–254 (auto-assigned within environment)

### Subnet Information

- **Per-environment subnet**: `/24` (255.255.255.0)
- **Customer-wide subnet**: `/16` (255.255.0.0)

## Environments

| ID | Name |
|----|------|
| 1 | Production |
| 2 | Preprod |
| 3 | UAT |
| 4 | QA |
| 5 | Staging |
| 6 | Development |

## Usage

### Running the Application

```bash
python3 ip_allocator.py
```

### Main Menu Options

1. **Add Customer** – Create a new customer
2. **Add Server IPs** – Allocate servers to a customer in an environment
3. **Show Customer** – View a specific customer's allocations
4. **Show All Customers** – Display all customers and their allocations
5. **Delete Customer** – Remove a customer and its allocations
6. **Show Environments** – View available environments and subnets for a customer
7. **Help** – Display help information
8. **Exit** – Close the application

### Example Workflow

1. Run `python3 ip_allocator.py`
2. Select option **1** to add a new customer (e.g., "Acme Corp")
3. Select option **2** to allocate server IPs
4. Choose the customer, environment, and number of servers
5. View allocated IPs and subnet information
6. Select option **4** to see all customers and their allocations

## Database

The application stores data in `ip_db.json`. This file is created automatically on first run and updated with each change. Do not commit this file to version control; use `.gitignore` to exclude it.

### Sample Database Structure

```json
{
  "next_customer_id": 2,
  "customers": [
    {
      "id": 1,
      "name": "Acme Corp",
      "envs": {
        "1": {
          "servers": [11, 12, 13]
        },
        "2": {
          "servers": [11]
        }
      }
    }
  ]
}
```

## Requirements

- Python 3.10+
- No external dependencies

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/mshoaib27/ip-allocator.git
   cd ip-allocator
   ```

2. Run the application:
   ```bash
   python3 ip_allocator.py
   ```

## License

MIT License
