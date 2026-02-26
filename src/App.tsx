import { useState, useEffect } from 'react';
import { api } from './api';
import { Customer, Environment } from './types';
import Dashboard from './components/Dashboard';
import CustomerForm from './components/CustomerForm';
import AllocationForm from './components/AllocationForm';

type Page = 'dashboard' | 'add-customer' | 'allocate-ips' | 'customer-details';

function App() {
  const [page, setPage] = useState<Page>('dashboard');
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [environments, setEnvironments] = useState<Environment[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);

  const loadCustomers = async () => {
    setLoading(true);
    try {
      const res = await api.getCustomers();
      setCustomers(res.data);
    } catch (error) {
      console.error('Failed to load customers:', error);
    }
    setLoading(false);
  };

  const loadEnvironments = async () => {
    try {
      const res = await api.getEnvironments();
      setEnvironments(res.data);
    } catch (error) {
      console.error('Failed to load environments:', error);
    }
  };

  useEffect(() => {
    loadCustomers();
    loadEnvironments();
  }, []);

  const handleAddCustomer = async (name: string) => {
    try {
      await api.createCustomer(name);
      await loadCustomers();
      setPage('dashboard');
    } catch (error) {
      console.error('Failed to add customer:', error);
    }
  };

  const handleAllocate = async (customerName: string, envId: number, count: number) => {
    try {
      await api.allocateIPs(customerName, envId, count);
      await loadCustomers();
      setPage('dashboard');
    } catch (error) {
      console.error('Failed to allocate IPs:', error);
    }
  };

  const handleSelectCustomer = (customer: Customer) => {
    setSelectedCustomer(customer);
    setPage('customer-details');
  };

  const handleDeleteCustomer = async (name: string) => {
    if (window.confirm(`Delete customer "${name}"?`)) {
      try {
        await api.deleteCustomer(name);
        await loadCustomers();
        setPage('dashboard');
      } catch (error) {
        console.error('Failed to delete customer:', error);
      }
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow">
        <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-blue-600">IP Allocator</h1>
          <div className="space-x-2">
            <button
              onClick={() => setPage('dashboard')}
              className={`px-4 py-2 rounded ${page === 'dashboard' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
            >
              Dashboard
            </button>
            <button
              onClick={() => setPage('add-customer')}
              className={`px-4 py-2 rounded ${page === 'add-customer' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
            >
              Add Customer
            </button>
            <button
              onClick={() => setPage('allocate-ips')}
              className={`px-4 py-2 rounded ${page === 'allocate-ips' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
            >
              Allocate IPs
            </button>
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 py-8">
        {loading && <p className="text-center text-gray-500">Loading...</p>}
        
        {page === 'dashboard' && (
          <Dashboard
            customers={customers}
            onSelectCustomer={handleSelectCustomer}
            onDeleteCustomer={handleDeleteCustomer}
          />
        )}
        
        {page === 'add-customer' && (
          <CustomerForm onSubmit={handleAddCustomer} />
        )}
        
        {page === 'allocate-ips' && (
          <AllocationForm
            customers={customers}
            environments={environments}
            onSubmit={handleAllocate}
          />
        )}
        
        {page === 'customer-details' && selectedCustomer && (
          <CustomerDetails customer={selectedCustomer} />
        )}
      </main>
    </div>
  );
}

function CustomerDetails({ customer }: { customer: Customer }) {
  return (
    <div className="bg-white p-6 rounded-lg shadow">
      <h2 className="text-2xl font-bold mb-4">{customer.name} (ID: {customer.id})</h2>
      <p className="mb-4">Customer prefix: 10.{customer.id}.x.x</p>
      
      {Object.keys(customer.envs).length === 0 ? (
        <p className="text-gray-500">No allocations yet</p>
      ) : (
        <div className="space-y-4">
          {Object.entries(customer.envs).map(([envId, env]) => (
            <div key={envId} className="border p-4 rounded">
              <h3 className="font-bold">Environment {envId}</h3>
              <p className="text-sm text-gray-600">Servers: {env.servers.join(', ')}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default App;