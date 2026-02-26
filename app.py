from flask import Flask, request, jsonify, render_template_string, send_file
from flask_cors import CORS
import json
import os
import csv
from io import StringIO, BytesIO
from ip_allocator import (
    load_db, save_db, find_customer, create_customer,
    allocate_servers, parse_env_id, parse_count,
    format_ip, format_subnet, ENV_MAP, SUBNET_MASK, SUBNET_CIDR, db_path
)

app = Flask(__name__)
CORS(app)

def get_db_path():
    return db_path()

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

@app.route('/api/customers', methods=['GET'])
def get_customers():
    try:
        db = load_db(get_db_path())
        customers = sorted(db.get("customers", []), key=lambda c: c["id"])
        return jsonify(customers)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers', methods=['POST'])
def add_customer():
    try:
        data = request.json
        name = data.get("name", "").strip()
        
        if not name:
            return jsonify({"error": "Customer name is required"}), 400
        
        db = load_db(get_db_path())
        customer = create_customer(db, name)
        save_db(get_db_path(), db)
        
        return jsonify(customer), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers/<name>', methods=['GET'])
def get_customer(name):
    try:
        db = load_db(get_db_path())
        customer = find_customer(db, name)
        
        if not customer:
            return jsonify({"error": "Customer not found"}), 404
        
        return jsonify(customer)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers/<name>', methods=['DELETE'])
def delete_customer(name):
    try:
        db = load_db(get_db_path())
        customer = find_customer(db, name)
        
        if not customer:
            return jsonify({"error": "Customer not found"}), 404
        
        db["customers"] = [c for c in db.get("customers", []) if c != customer]
        save_db(get_db_path(), db)
        
        return jsonify({"message": "Customer deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers/<name>/allocate', methods=['POST'])
def allocate_ips(name):
    try:
        data = request.json
        env_id_str = data.get("env_id", "")
        count_str = data.get("count", "")
        
        db = load_db(get_db_path())
        customer = find_customer(db, name)
        
        if not customer:
            return jsonify({"error": "Customer not found"}), 404
        
        env_id = parse_env_id(env_id_str)
        count = parse_count(count_str)
        allocated = allocate_servers(customer, env_id, count)
        
        save_db(get_db_path(), db)
        
        ips = [format_ip(customer["id"], env_id, server_id) for server_id in allocated]
        subnet = format_subnet(customer["id"], env_id)
        
        return jsonify({
            "ips": ips,
            "subnet": subnet,
            "subnet_mask": SUBNET_MASK,
            "count": len(allocated)
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/environments', methods=['GET'])
def get_environments():
    try:
        envs = [{"id": k, "name": v} for k, v in sorted(ENV_MAP.items())]
        return jsonify(envs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/allocations', methods=['GET'])
def get_allocations():
    """Get all allocated IPs with customer and environment details."""
    try:
        db = load_db(get_db_path())
        allocations = []
        
        for customer in db.get("customers", []):
            for env_id_str, env_data in customer.get("envs", {}).items():
                env_id = int(env_id_str)
                env_name = ENV_MAP.get(env_id, "unknown")
                
                for server_id in env_data.get("servers", []):
                    ip_address = format_ip(customer["id"], env_id, server_id)
                    subnet = format_subnet(customer["id"], env_id)
                    
                    allocations.append({
                        "ip_address": ip_address,
                        "customer": customer["name"],
                        "customer_id": customer["id"],
                        "environment": env_name,
                        "env_id": env_id,
                        "subnet": subnet,
                        "server_id": server_id
                    })
        
        return jsonify(sorted(allocations, key=lambda x: (x["customer"], x["env_id"], x["server_id"])))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/export', methods=['GET'])
def export_allocations():
    """Export allocated IPs as CSV with optional filters."""
    try:
        customer_filter = request.args.get('customer', '').lower()
        env_filter = request.args.get('env', '').lower()
        
        db = load_db(get_db_path())
        allocations = []
        
        for customer in db.get("customers", []):
            # Filter by customer name
            if customer_filter and customer_filter not in customer["name"].lower():
                continue
                
            for env_id_str, env_data in customer.get("envs", {}).items():
                env_id = int(env_id_str)
                env_name = ENV_MAP.get(env_id, "unknown")
                
                # Filter by environment
                if env_filter and env_filter not in env_name.lower():
                    continue
                
                for server_id in env_data.get("servers", []):
                    ip_address = format_ip(customer["id"], env_id, server_id)
                    subnet = format_subnet(customer["id"], env_id)
                    
                    allocations.append({
                        "IP Address": ip_address,
                        "Customer": customer["name"],
                        "Customer ID": customer["id"],
                        "Environment": env_name.upper(),
                        "Subnet": subnet,
                        "Server ID": server_id
                    })
        
        allocations = sorted(allocations, key=lambda x: (x["Customer"], x["Environment"], x["Server ID"]))
        
        # Create CSV
        output = StringIO()
        if allocations:
            writer = csv.DictWriter(output, fieldnames=["IP Address", "Customer", "Customer ID", "Environment", "Subnet", "Server ID"])
            writer.writeheader()
            writer.writerows(allocations)
        else:
            output.write("No allocations found for the specified filters.\n")
        
        # Convert to bytes
        csv_bytes = BytesIO(output.getvalue().encode('utf-8'))
        csv_bytes.seek(0)
        
        # Generate filename
        filename = "ip_allocations"
        if customer_filter:
            filename += f"_{customer_filter}"
        if env_filter:
            filename += f"_{env_filter}"
        filename += ".csv"
        
        return send_file(
            csv_bytes,
            mimetype='text/csv',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/', methods=['GET'])
def dashboard():
    """Serve the dashboard HTML."""
    html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>IP Allocator Dashboard</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }
            .container {
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 15px;
                box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                overflow: hidden;
            }
            .header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px 30px;
                text-align: center;
            }
            .header h1 { font-size: 2.5em; margin-bottom: 10px; }
            .header p { font-size: 1.1em; opacity: 0.9; }
            .content {
                padding: 40px;
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 40px;
            }
            .full-section {
                grid-column: 1 / -1;
            }
            .section {
                background: #f8f9fa;
                border-radius: 10px;
                padding: 25px;
                border-left: 5px solid #667eea;
            }
            .section h2 {
                color: #333;
                margin-bottom: 20px;
                font-size: 1.5em;
            }
            .form-group {
                margin-bottom: 15px;
            }
            .form-group label {
                display: block;
                margin-bottom: 8px;
                color: #555;
                font-weight: 600;
            }
            .form-group input, .form-group select {
                width: 100%;
                padding: 12px;
                border: 2px solid #e0e0e0;
                border-radius: 6px;
                font-size: 1em;
                transition: border-color 0.3s;
            }
            .form-group input:focus, .form-group select:focus {
                outline: none;
                border-color: #667eea;
                box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
            }
            button {
                width: 100%;
                padding: 12px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 1em;
                font-weight: 600;
                cursor: pointer;
                transition: transform 0.2s;
            }
            button:hover { transform: translateY(-2px); box-shadow: 0 10px 20px rgba(102,126,234,0.3); }
            button:active { transform: translateY(0); }
            .customers-list {
                max-height: 400px;
                overflow-y: auto;
            }
            .customer-card {
                background: white;
                padding: 15px;
                border-radius: 8px;
                margin-bottom: 12px;
                border: 2px solid #e0e0e0;
                transition: all 0.3s;
            }
            .customer-card:hover {
                border-color: #667eea;
                box-shadow: 0 5px 15px rgba(102,126,234,0.2);
            }
            .customer-name {
                font-weight: 700;
                color: #333;
                margin-bottom: 8px;
                font-size: 1.1em;
            }
            .customer-id {
                color: #999;
                font-size: 0.9em;
                margin-bottom: 10px;
            }
            .customer-actions {
                display: flex;
                gap: 8px;
            }
            .btn-small {
                flex: 1;
                padding: 8px;
                font-size: 0.85em;
                border-radius: 4px;
                background: #667eea;
                color: white;
                border: none;
                cursor: pointer;
                transition: background 0.3s;
            }
            .btn-small:hover { background: #764ba2; }
            .btn-delete { background: #e74c3c; }
            .btn-delete:hover { background: #c0392b; }
            .allocated-ips {
                background: white;
                padding: 12px;
                border-radius: 6px;
                margin-top: 15px;
                border-left: 4px solid #27ae60;
            }
            .ip-list {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                margin-top: 10px;
            }
            .ip-badge {
                background: #27ae60;
                color: white;
                padding: 6px 12px;
                border-radius: 20px;
                font-size: 0.9em;
                font-family: monospace;
            }
            .alert {
                padding: 15px;
                border-radius: 6px;
                margin-bottom: 15px;
            }
            .alert-success {
                background: #d4edda;
                color: #155724;
                border: 1px solid #c3e6cb;
            }
            .alert-error {
                background: #f8d7da;
                color: #721c24;
                border: 1px solid #f5c6cb;
            }
            .stats {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 15px;
                margin-bottom: 30px;
            }
            .stat-card {
                background: white;
                padding: 20px;
                border-radius: 8px;
                text-align: center;
                border-top: 4px solid #667eea;
            }
            .stat-number {
                font-size: 2em;
                font-weight: 700;
                color: #667eea;
                margin-bottom: 5px;
            }
            .stat-label {
                color: #999;
                font-size: 0.9em;
            }
            .full-width { grid-column: 1 / -1; }
            .full-width { grid-column: 1 / -1; }
            .ip-table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
            }
            .ip-table thead {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }
            .ip-table th {
                padding: 15px;
                text-align: left;
                font-weight: 600;
                border: none;
            }
            .ip-table td {
                padding: 12px 15px;
                border-bottom: 1px solid #e0e0e0;
            }
            .ip-table tbody tr:hover {
                background: #f0f2ff;
            }
            .ip-table tbody tr:last-child td {
                border-bottom: none;
            }
            .ip-badge-table {
                background: #667eea;
                color: white;
                padding: 6px 12px;
                border-radius: 4px;
                font-family: monospace;
                font-weight: 600;
            }
            .env-badge {
                display: inline-block;
                padding: 5px 10px;
                border-radius: 4px;
                font-size: 0.85em;
                font-weight: 600;
                margin: 0;
            }
            .env-prod { background: #e74c3c; color: white; }
            .env-preprod { background: #f39c12; color: white; }
            .env-uat { background: #3498db; color: white; }
            .env-qa { background: #9b59b6; color: white; }
            .env-staging { background: #1abc9c; color: white; }
            .env-dev { background: #27ae60; color: white; }
            .table-search {
                margin-bottom: 15px;
                display: flex;
                gap: 10px;
            }
            .table-search input {
                flex: 1;
                padding: 10px;
                border: 2px solid #e0e0e0;
                border-radius: 6px;
            }
            .no-data {
                text-align: center;
                padding: 40px;
                color: #999;
            }
            @media (max-width: 1024px) {
                .content { grid-template-columns: 1fr; }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🌐 IP Allocator Dashboard</h1>
                <p>Manage IP allocations across customers and environments</p>
            </div>
            <div class="content">
                <div class="section">
                    <h2>📊 Statistics</h2>
                    <div class="stats" id="stats">
                        <div class="stat-card">
                            <div class="stat-number" id="totalCustomers">0</div>
                            <div class="stat-label">Total Customers</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-number" id="totalIPs">0</div>
                            <div class="stat-label">Total IPs Allocated</div>
                        </div>
                    </div>
                    <h2>👥 Customers</h2>
                    <div class="customers-list" id="customersList"></div>
                </div>
                <div class="section">
                    <h2>➕ Add Customer</h2>
                    <div id="addCustomerAlert"></div>
                    <form id="addCustomerForm">
                        <div class="form-group">
                            <label>Customer Name</label>
                            <input type="text" id="customerName" required placeholder="e.g., Acme Corp">
                        </div>
                        <button type="submit">Create Customer</button>
                    </form>
                    
                    <h2 style="margin-top: 30px;">🖥️ Allocate IPs</h2>
                    <div id="allocateAlert"></div>
                    <form id="allocateForm">
                        <div class="form-group">
                            <label>Select Customer</label>
                            <select id="allocateCustomer" required>
                                <option value="">Choose a customer...</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Environment</label>
                            <select id="allocateEnv" required>
                                <option value="">Choose environment...</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Number of Servers</label>
                            <input type="number" id="allocateCount" min="1" required placeholder="e.g., 3">
                        </div>
                        <button type="submit">Allocate IPs</button>
                    </form>
                </div>
            </div>
            
            <div class="section full-section">
                <h2>📋 All Allocated IPs</h2>
                <div style="display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap;">
                    <input type="text" id="searchTable" placeholder="Search by IP, Customer, or Environment..." style="flex: 1; min-width: 200px; padding: 10px; border: 2px solid #e0e0e0; border-radius: 6px;" />
                    <button onclick="openExportModal()" style="background: #27ae60; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-weight: 600;">📥 Export as CSV</button>
                </div>
                <div id="allocationsTableContainer">
                    <div class="no-data">Loading allocations...</div>
                </div>
            </div>
        </div>

        <!-- Export Modal -->
        <div id="exportModal" style="display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.7); z-index: 1000; justify-content: center; align-items: center;">
            <div style="background: white; border-radius: 15px; padding: 30px; max-width: 400px; width: 90%; box-shadow: 0 20px 60px rgba(0,0,0,0.3);">
                <h2 style="margin-bottom: 20px; color: #333;">📥 Export IP Allocations</h2>
                <div class="form-group">
                    <label>Filter by Customer (optional)</label>
                    <input type="text" id="exportCustomer" placeholder="Leave blank for all customers">
                </div>
                <div class="form-group">
                    <label>Filter by Environment (optional)</label>
                    <select id="exportEnv">
                        <option value="">All Environments</option>
                        <option value="prod">Production</option>
                        <option value="preprod">Preprod</option>
                        <option value="uat">UAT</option>
                        <option value="qa">QA</option>
                        <option value="staging">Staging</option>
                        <option value="dev">Development</option>
                    </select>
                </div>
                <div style="display: flex; gap: 10px;">
                    <button onclick="downloadCSV()" style="flex: 1; background: #27ae60; color: white; padding: 12px; border-radius: 6px; border: none; cursor: pointer; font-weight: 600;">Download CSV</button>
                    <button onclick="closeExportModal()" style="flex: 1; background: #95a5a6; color: white; padding: 12px; border-radius: 6px; border: none; cursor: pointer; font-weight: 600;">Cancel</button>
                </div>
            </div>
        </div>

        <script>
            const API_BASE = '/api';

            async function loadCustomers() {
                try {
                    const res = await fetch(`${API_BASE}/customers`);
                    const customers = await res.json();
                    displayCustomers(customers);
                    updateStats(customers);
                    updateCustomerSelect(customers);
                    loadAllocations();
                } catch (e) {
                    console.error('Error loading customers:', e);
                }
            }

            async function loadAllocations() {
                try {
                    const res = await fetch(`${API_BASE}/allocations`);
                    const allocations = await res.json();
                    displayAllocations(allocations);
                } catch (e) {
                    console.error('Error loading allocations:', e);
                }
            }

            async function loadEnvironments() {
                try {
                    const res = await fetch(`${API_BASE}/environments`);
                    const envs = await res.json();
                    const select = document.getElementById('allocateEnv');
                    select.innerHTML = '<option value="">Choose environment...</option>';
                    envs.forEach(env => {
                        const opt = document.createElement('option');
                        opt.value = env.id;
                        opt.textContent = env.name;
                        select.appendChild(opt);
                    });
                } catch (e) {
                    console.error('Error loading environments:', e);
                }
            }

            function displayCustomers(customers) {
                const list = document.getElementById('customersList');
                if (customers.length === 0) {
                    list.innerHTML = '<p style="color: #999; text-align: center;">No customers yet</p>';
                    return;
                }
                list.innerHTML = customers.map(c => `
                    <div class="customer-card">
                        <div class="customer-name">${c.name}</div>
                        <div class="customer-id">ID: ${c.id}</div>
                        <div style="color: #666; font-size: 0.9em; margin-bottom: 10px;">
                            Allocations: ${Object.keys(c.envs || {}).length}
                        </div>
                        <div class="customer-actions">
                            <button class="btn-small" onclick="viewCustomer('${c.name}')">View</button>
                            <button class="btn-small btn-delete" onclick="delCustomer('${c.name}')">Delete</button>
                        </div>
                    </div>
                `).join('');
            }

            function updateCustomerSelect(customers) {
                const select = document.getElementById('allocateCustomer');
                select.innerHTML = '<option value="">Choose a customer...</option>';
                customers.forEach(c => {
                    const opt = document.createElement('option');
                    opt.value = c.name;
                    opt.textContent = c.name;
                    select.appendChild(opt);
                });
            }

            function updateStats(customers) {
                document.getElementById('totalCustomers').textContent = customers.length;
                let totalIPs = 0;
                customers.forEach(c => {
                    Object.values(c.envs || {}).forEach(env => {
                        totalIPs += (env.servers || []).length;
                    });
                });
                document.getElementById('totalIPs').textContent = totalIPs;
            }

            function displayAllocations(allocations) {
                const container = document.getElementById('allocationsTableContainer');
                
                if (allocations.length === 0) {
                    container.innerHTML = '<div class="no-data">No IP allocations yet. Create a customer and allocate IPs to get started!</div>';
                    return;
                }

                const envColors = {
                    'prod': 'env-prod',
                    'preprod': 'env-preprod',
                    'uat': 'env-uat',
                    'qa': 'env-qa',
                    'staging': 'env-staging',
                    'dev': 'env-dev'
                };

                const html = `
                    <table class="ip-table" id="allocationsTable">
                        <thead>
                            <tr>
                                <th>IP Address</th>
                                <th>Customer</th>
                                <th>Environment</th>
                                <th>Subnet</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${allocations.map(a => `
                                <tr>
                                    <td><span class="ip-badge-table">${a.ip_address}</span></td>
                                    <td>${a.customer}</td>
                                    <td><span class="env-badge ${envColors[a.environment] || ''}">${a.environment.toUpperCase()}</span></td>
                                    <td><code style="background: #f0f0f0; padding: 3px 6px; border-radius: 3px;">${a.subnet}</code></td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
                container.innerHTML = html;
                attachSearchListener(allocations);
            }

            function attachSearchListener(allocations) {
                const searchInput = document.getElementById('searchTable');
                searchInput.addEventListener('input', (e) => {
                    const query = e.target.value.toLowerCase();
                    const table = document.getElementById('allocationsTable');
                    const rows = table.querySelectorAll('tbody tr');
                    
                    rows.forEach(row => {
                        const text = row.textContent.toLowerCase();
                        row.style.display = text.includes(query) ? '' : 'none';
                    });
                });
            }

            async function viewCustomer(name) {
                try {
                    const res = await fetch(`${API_BASE}/customers/${name}`);
                    const customer = await res.json();
                    alert(`Customer: ${customer.name}\\nID: ${customer.id}\\nEnvironments: ${Object.keys(customer.envs || {}).length}`);
                } catch (e) {
                    alert('Error loading customer');
                }
            }

            async function delCustomer(name) {
                if (!confirm(`Delete customer "${name}"? This cannot be undone.`)) return;
                try {
                    const res = await fetch(`${API_BASE}/customers/${name}`, { method: 'DELETE' });
                    if (res.ok) {
                        showAlert('addCustomerAlert', 'Customer deleted successfully', 'success');
                        loadCustomers();
                    } else {
                        showAlert('addCustomerAlert', 'Error deleting customer', 'error');
                    }
                } catch (e) {
                    showAlert('addCustomerAlert', 'Error deleting customer', 'error');
                }
            }

            document.getElementById('addCustomerForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const name = document.getElementById('customerName').value.trim();
                if (!name) return;
                try {
                    const res = await fetch(`${API_BASE}/customers`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ name })
                    });
                    if (res.status === 201) {
                        showAlert('addCustomerAlert', 'Customer created successfully!', 'success');
                        document.getElementById('customerName').value = '';
                        loadCustomers();
                    } else {
                        const data = await res.json();
                        showAlert('addCustomerAlert', data.error || 'Error creating customer', 'error');
                    }
                } catch (e) {
                    showAlert('addCustomerAlert', 'Network error', 'error');
                }
            });

            document.getElementById('allocateForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const customerName = document.getElementById('allocateCustomer').value;
                const envId = document.getElementById('allocateEnv').value;
                const count = document.getElementById('allocateCount').value;
                if (!customerName || !envId || !count) return;
                try {
                    const res = await fetch(`${API_BASE}/customers/${customerName}/allocate`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ env_id: envId, count })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        const ipsHtml = data.ips.map(ip => `<span class="ip-badge">${ip}</span>`).join('');
                        showAlert('allocateAlert', `✓ Allocated ${data.count} IPs<br>Subnet: ${data.subnet}`, 'success');
                        document.getElementById('allocateForm').reset();
                        loadCustomers();
                    } else {
                        showAlert('allocateAlert', data.error || 'Error allocating IPs', 'error');
                    }
                } catch (e) {
                    showAlert('allocateAlert', 'Network error', 'error');
                }
            });

            function showAlert(elementId, message, type) {
                const el = document.getElementById(elementId);
                el.innerHTML = `<div class="alert alert-${type}">${message}</div>`;
                setTimeout(() => { el.innerHTML = ''; }, 5000);
            }

            function openExportModal() {
                document.getElementById('exportModal').style.display = 'flex';
            }

            function closeExportModal() {
                document.getElementById('exportModal').style.display = 'none';
                document.getElementById('exportCustomer').value = '';
                document.getElementById('exportEnv').value = '';
            }

            function downloadCSV() {
                const customer = document.getElementById('exportCustomer').value.trim();
                const env = document.getElementById('exportEnv').value.trim();
                
                let url = `${API_BASE}/export`;
                const params = [];
                if (customer) params.push(`customer=${encodeURIComponent(customer)}`);
                if (env) params.push(`env=${encodeURIComponent(env)}`);
                
                if (params.length > 0) {
                    url += '?' + params.join('&');
                }
                
                // Trigger download
                const link = document.createElement('a');
                link.href = url;
                link.download = 'ip_allocations.csv';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                
                closeExportModal();
            }

            // Close modal on Escape key
            document.addEventListener('keydown', (e) => {
                if (e.key === 'Escape') {
                    closeExportModal();
                }
            });

            // Initialize
            loadCustomers();
            loadEnvironments();
            setInterval(loadCustomers, 10000); // Refresh every 10s
        </script>
    </body>
    </html>
    """
    return render_template_string(html)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)